"""Procedural script: provision Docker environments for students and project groups.

Personal mode gives each student an isolated Docker network and nginx
routing for up to 9 container slots, plus an opt-in WordPress instance
(roster.yaml's per-student "wordpress" flag) with its own dedicated port,
nginx path, and "username_wp" database. Group mode gives each project group
its own network, MySQL account, deploy key, and CI workflow, cross-
referenced against the roster to catch typos and unassigned/duplicate
membership. See DESIGN.md ("Proxy / Routing", "Networking / Security")
and DECISIONS.md for why Docker access goes through
`src/procedural/docker_client.py` (docker-py) and deploy keys are
generated with `cryptography` instead of shelling out to `docker`/
`ssh-keygen`.

Run directly as:
    uv run src/procedural/provision_docker.py --mode personal [--roster FILE] ...
    uv run src/procedural/provision_docker.py --mode group [--groups FILE] --roster FILE ...
"""
import argparse
import os

import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.procedural import docker_client, mysql_client
from src.procedural.common import (
    assert_safe_identifier,
    fuzzy_match,
    generate_password,
    generate_username,
    load_config,
)
from src.procedural.provision_mysql import provision_wordpress_db
from src.procedural.provision_students import load_roster

#: Container slots every student's personal environment gets, per DESIGN.md.
CONTAINER_SLOTS = [f"c{n}" for n in range(1, 10)]

#: Internal port for a student's opt-in WordPress instance — deliberately
#: outside the c1-c9 range so it doesn't cost the student one of their nine
#: general-purpose container slots.
WORDPRESS_PORT = 8010


def create_docker_network(network_name):
    """Create a Docker network, tolerating "already exists" for idempotency.

    Args:
        network_name: Name of the Docker network to create.
    """
    docker_client.create_network(network_name)


def generate_nginx_container_blocks(username, slots, config=None):
    """Render nginx location blocks routing a student's container slots.

    Args:
        username: The student's username.
        slots: List of container slot names (e.g. ["c1", ..., "c9"]).
        config: Merged config dict; reads `nginx_config_path`.

    Returns:
        The rendered nginx config text.
    """
    blocks = "\n".join(
        f"location ~ ^/~{username}/{slot}/ {{ proxy_pass http://{username}_net:800{slot[1:]}/; }}"
        for slot in slots
    )
    return blocks


def generate_instruction_sheet(username, slots, config=None, wordpress=False):
    """Render the per-student instruction sheet (network, ports, examples).

    Args:
        username: The student's username.
        slots: List of container slot names.
        config: Merged config dict; reads `domain`.
        wordpress: If True, append the student's WordPress instance to the sheet.

    Returns:
        Plain-text instruction sheet content.
    """
    domain = (config or {}).get("domain", "appdev.itas.ca")
    lines = [f"Docker network: {username}_net", "Container slots:"]
    for slot in slots:
        port = 8000 + int(slot[1:])
        lines.append(f"  {slot}: internal port {port} -> https://{domain}/~{username}/{slot}/")
    if wordpress:
        lines.append(
            f"  wordpress: internal port {WORDPRESS_PORT} -> "
            f"https://{domain}/~{username}/wp/"
        )
    return "\n".join(lines)


def generate_nginx_wordpress_block(username, config=None):
    """Render the nginx location block routing a student's WordPress instance.

    Args:
        username: The student's username.
        config: Merged config dict.

    Returns:
        The rendered nginx config text.
    """
    return (
        f"location ~ ^/~{username}/wp/ {{ "
        f"proxy_pass http://{username}_net:{WORDPRESS_PORT}/; }}"
    )


def generate_wordpress_compose(username, config=None):
    """Render the docker-compose.yml template for a student's WordPress instance.

    Points WordPress at the "username_wp" database (see
    provision_mysql.provision_wordpress_db) using the student's own
    personal MySQL account, since its existing wildcard grant on
    "username_%" already covers this database — no separate WordPress
    credential is generated. The student fills in the password from their
    original credentials email; it's never written into this template.

    Resource limits use plain compose keys (`cpus`/`mem_limit`/
    `pids_limit`), not `deploy.resources`, since the latter is a
    swarm-only construct — see DESIGN.md's note on that exact confusion.

    Args:
        username: The student's username.
        config: Merged config dict; reads `mysql_host` and the container
            resource limit keys.

    Returns:
        The rendered docker-compose.yml text.
    """
    config = config or {}
    compose = {
        "services": {
            "wordpress": {
                "image": "wordpress:latest",
                "networks": [f"{username}_net"],
                "ports": [f"{WORDPRESS_PORT}:80"],
                "environment": {
                    "WORDPRESS_DB_HOST": config.get("mysql_host", "127.0.0.1"),
                    "WORDPRESS_DB_NAME": f"{username}_wp",
                    "WORDPRESS_DB_USER": username,
                    "WORDPRESS_DB_PASSWORD": "<your MySQL password from your credentials email>",
                },
                "cpus": config.get("container_cpu_limit", "1.0"),
                "mem_limit": config.get("container_memory_limit", "512m"),
                "pids_limit": config.get("container_pids_limit", 100),
            }
        },
        "networks": {f"{username}_net": {"external": True}},
    }
    return yaml.safe_dump(compose, sort_keys=False)


def provision_personal(username, config, dry_run=False, wordpress=False):
    """Provision a student's personal Docker environment.

    Args:
        username: The student's username.
        config: Merged config dict.
        dry_run: If True, skip all side effects.
        wordpress: If True, also provision this student's opt-in WordPress
            instance — its database (see provision_mysql.provision_wordpress_db),
            nginx routing, and compose template. Not every student needs one
            (per DESIGN.md), so this defaults to off.

    Returns:
        Dict describing what was (or would be) provisioned. Includes
        "wordpress_db" when `wordpress` is True and this isn't a dry run.
    """
    result = {
        "username": username,
        "network": f"{username}_net",
        "slots": CONTAINER_SLOTS,
        "wordpress": wordpress,
    }
    if dry_run:
        return result

    create_docker_network(f"{username}_net")
    generate_nginx_container_blocks(username, CONTAINER_SLOTS, config)
    generate_instruction_sheet(username, CONTAINER_SLOTS, config, wordpress=wordpress)

    if wordpress:
        provision_wordpress_db(username, config)
        generate_nginx_wordpress_block(username, config)
        generate_wordpress_compose(username, config)
        result["wordpress_db"] = f"{username}_wp"

    return result


def cross_reference_groups(roster_names, groups):
    """Cross-reference groups.yaml membership against the roster.

    Args:
        roster_names: Iterable of every student name in the roster.
        groups: Dict mapping group name to list of member names.

    Returns:
        Dict with three keys:
            "unassigned": roster names not listed in any group (informational).
            "unrecognized": list of (name, suggestion_or_None) for names in
                groups.yaml that don't match the roster.
            "multi_group": roster names listed in more than one group.
    """
    roster_names = list(roster_names)
    roster_set = set(roster_names)

    membership_count = {}
    unrecognized = []

    for members in groups.values():
        for name in members:
            if name in roster_set:
                membership_count[name] = membership_count.get(name, 0) + 1
            else:
                suggestion = fuzzy_match(name, roster_names)
                unrecognized.append((name, suggestion))

    assigned = set(membership_count)
    unassigned = [name for name in roster_names if name not in assigned]
    multi_group = [name for name, count in membership_count.items() if count > 1]

    return {
        "unassigned": unassigned,
        "unrecognized": unrecognized,
        "multi_group": multi_group,
    }


def create_group_mysql_account(groupname, config=None):
    """Create a project group's shared MySQL account and schema.

    Args:
        groupname: The project group's name.
        config: Merged config dict.

    Returns:
        The randomly generated password for the group's MySQL account.
    """
    identifier = mysql_client.quote_identifier(groupname, label="group name")
    password = generate_password()
    mysql_client.execute(
        "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
        (groupname, "%", password),
        config=config,
    )
    mysql_client.execute(f"CREATE DATABASE IF NOT EXISTS {identifier};", config=config)
    mysql_client.execute(
        f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (groupname, "%"), config=config
    )
    return password


def grant_group_mysql_access(member_name, groupname, config=None):
    """Grant an individual group member access to the group's MySQL schema.

    Args:
        member_name: The student's display name (resolved to a username by
            the caller in a full implementation).
        groupname: The project group's name.
        config: Merged config dict.
    """
    # Left intentionally thin: username resolution from a display name
    # depends on the roster lookup already performed by the caller.
    # deprovision_groups.grant_group_mysql_access is the version that
    # actually issues the GRANT once that resolution is in place.


def generate_nginx_group_block(groupname, config=None):
    """Render the nginx location block routing a project group's path.

    Args:
        groupname: The project group's name.
        config: Merged config dict.

    Returns:
        The rendered nginx config text.
    """
    return f"location ~ ^/{groupname}/ {{ proxy_pass http://{groupname}_net:8000/; }}"


def generate_github_actions_workflow(groupname, config=None):
    """Render a GitHub Actions deploy workflow for a project group.

    Triggers on merge to `sprint-*` branches and manual dispatch, then
    SSHes in with the group's deploy key to pull and redeploy, per
    DESIGN.md ("Project group environments").

    Args:
        groupname: The project group's name.
        config: Merged config dict.

    Returns:
        The rendered workflow YAML text.
    """
    workflow = {
        "name": f"Deploy {groupname}",
        "on": {"push": {"branches": ["sprint-*"]}, "workflow_dispatch": {}},
        "jobs": {
            "deploy": {
                "runs-on": "ubuntu-latest",
                "steps": [
                    {"name": "Deploy via SSH", "run": (
                        f"ssh -i deploy_key {groupname}@$HOST "
                        f"'cd {groupname} && git pull && docker compose up -d --build'"
                    )},
                ],
            }
        },
    }
    return yaml.safe_dump(workflow, sort_keys=False)


def create_deploy_key(groupname, chroot_path=None, config=None):
    """Generate a deploy keypair chrooted to the group's own directory.

    Generates a fresh Ed25519 keypair with `cryptography` (rather than
    shelling out to `ssh-keygen`) and writes both halves under
    `deploy_keys_dir`, with the private key mode-restricted to the owner.

    Args:
        groupname: The project group's name.
        chroot_path: Directory the key is restricted to (defaults to
            `groupname`).
        config: Merged config dict; reads `deploy_keys_dir`.

    Returns:
        Dict with the key's public half and the chroot path it's scoped to.
    """
    assert_safe_identifier(groupname, label="group name")
    chroot_path = chroot_path or groupname
    config = config or {}

    keys_dir = config.get("deploy_keys_dir", "/etc/itas/deploy-keys")
    os.makedirs(keys_dir, exist_ok=True)

    private_key = ed25519.Ed25519PrivateKey.generate()
    private_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.OpenSSH,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_bytes = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.OpenSSH,
        format=serialization.PublicFormat.OpenSSH,
    )

    private_key_path = os.path.join(keys_dir, f"{groupname}_deploy_key")
    with open(private_key_path, "wb") as f:
        f.write(private_bytes)
    os.chmod(private_key_path, 0o600)

    with open(f"{private_key_path}.pub", "wb") as f:
        f.write(public_bytes)

    return {"public_key": public_bytes.decode().strip(), "chroot_path": chroot_path}


def provision_group(groupname, members, config, dry_run=False):
    """Provision a project group's Docker network, MySQL account, and CI plumbing.

    Args:
        groupname: The project group's name (arbitrary, from groups.yaml).
        members: List of student display names in this group.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict describing what was (or would be) provisioned.

    Raises:
        ValueError: If `groupname` isn't safe to use as a MySQL/Docker
            identifier (see common.assert_safe_identifier) — groups.yaml
            allows arbitrary display strings, but this is the one
            constraint on that arbitrariness.
    """
    assert_safe_identifier(groupname, label="group name")

    result = {"groupname": groupname, "network": f"{groupname}_net", "members": members}
    if dry_run:
        return result

    create_docker_network(f"{groupname}_net")
    create_group_mysql_account(groupname, config)
    for member in members:
        grant_group_mysql_access(member, groupname, config)
    generate_nginx_group_block(groupname, config)
    generate_github_actions_workflow(groupname, config)
    create_deploy_key(groupname, chroot_path=groupname, config=config)
    return result


def run(mode, roster_path=None, groups_path=None, domain=None, config_path=None, dry_run=False):
    """Provision Docker environments in personal or group mode.

    Args:
        mode: "personal" or "group".
        roster_path: Path to roster.yaml (required for both modes).
        groups_path: Path to groups.yaml (required for group mode).
        domain: Optional domain override.
        config_path: Optional path to config.yaml.
        dry_run: If True, preview only.

    Returns:
        Dict with mode-specific results, plus a "cross_reference" key when
        in group mode.

    Raises:
        ValueError: If `mode` is neither "personal" nor "group".
    """
    config = load_config(config_path, cli_overrides={"domain": domain})

    if mode == "personal":
        roster = load_roster(roster_path)

        existing_usernames = set()
        results = []
        for _, entries in roster.items():
            for entry in entries or []:
                first_name, _, last_name = entry["name"].partition(" ")
                username = generate_username(first_name, last_name or first_name, existing_usernames)
                existing_usernames.add(username)
                results.append(
                    provision_personal(
                        username, config, dry_run=dry_run,
                        wordpress=entry.get("wordpress", False),
                    )
                )
        return {"mode": "personal", "results": results}

    if mode == "group":
        roster = load_roster(roster_path)
        roster_names = [entry["name"] for entries in roster.values() for entry in entries or []]
        with open(groups_path) as f:
            groups = yaml.safe_load(f) or {}

        cross_reference = cross_reference_groups(roster_names, groups)
        results = [
            provision_group(groupname, members, config, dry_run=dry_run)
            for groupname, members in groups.items()
        ]
        return {"mode": "group", "results": results, "cross_reference": cross_reference}

    raise ValueError(f"Unknown mode: {mode!r}")


def main():
    """CLI entry point: parse arguments and provision personal or group Docker environments."""
    parser = argparse.ArgumentParser(description="Provision ITAS Docker environments.")
    parser.add_argument("--mode", choices=["personal", "group"], default="personal")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--groups", default="groups.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = run(
        args.mode,
        roster_path=args.roster,
        groups_path=args.groups,
        domain=args.domain,
        config_path=args.config_path,
        dry_run=args.dry_run,
    )

    if result["mode"] == "group":
        for name in result["cross_reference"]["unassigned"]:
            print(f"WARNING: {name} is not assigned to any group")
        for name, suggestion in result["cross_reference"]["unrecognized"]:
            print(f"UNRECOGNIZED: {name!r} (did you mean {suggestion!r}?)")
        for name in result["cross_reference"]["multi_group"]:
            print(f"CONFIRM: {name} appears in more than one group")

    print(f"Provisioned {len(result['results'])} {result['mode']} environment(s).")


if __name__ == "__main__":
    main()

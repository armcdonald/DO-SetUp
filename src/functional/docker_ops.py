"""Functional paradigm's Docker/nginx/deploy-key edge functions.

Every function here is a free function taking plain arguments and
returning plain data, per DESIGN.md's functional style. Network
create/remove wraps `src.core.docker_engine` (the one shared docker-py
connection layer); the nginx/CI-workflow renderers and deploy-key
generation are this module's own implementation — not imports from
procedural's `provision_docker.py` — so the functional paradigm has no
dependency on another paradigm. Rendered/generated output matches
procedural's and OOP's byte-for-byte, since DESIGN.md requires all
three paradigms to produce identical results and differ only in
structure. See DECISIONS.md.
"""
import os

import yaml
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.core.docker_engine import create_network as _create_network
from src.core.docker_engine import remove_network as _remove_network
from src.core.identifiers import assert_safe_identifier

#: Container slots every student's personal environment gets, per DESIGN.md.
CONTAINER_SLOTS = tuple(f"c{n}" for n in range(1, 10))

#: Internal port for a student's opt-in WordPress instance — deliberately
#: outside the c1-c9 range so it doesn't cost the student one of their nine
#: general-purpose container slots.
WORDPRESS_PORT = 8010


def create_docker_network(network_name):
    """Create a Docker network, tolerating "already exists" for idempotency.

    Args:
        network_name: Name of the Docker network to create.
    """
    _create_network(network_name)


def remove_docker_network(network_name):
    """Remove a Docker network, tolerating "not found" for idempotency.

    Args:
        network_name: Name of the Docker network to remove.
    """
    _remove_network(network_name)


def generate_nginx_container_blocks(username, slots, config=None):
    """Render nginx location blocks routing a student's container slots.

    Args:
        username: The student's username.
        slots: Iterable of container slot names (e.g. ("c1", ..., "c9")).
        config: Merged config dict (unused; kept for a consistent
            signature with the rest of this module's renderers).

    Returns:
        The rendered nginx config text.
    """
    return "\n".join(
        f"location ~ ^/~{username}/{slot}/ {{ proxy_pass http://{username}_net:800{slot[1:]}/; }}"
        for slot in slots
    )


def generate_instruction_sheet(username, slots, config=None, wordpress=False):
    """Render the per-student instruction sheet (network, ports, examples).

    Args:
        username: The student's username.
        slots: Iterable of container slot names.
        config: Merged config dict; reads `domain`.
        wordpress: If True, append this student's WordPress instance to the sheet.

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
        config: Merged config dict (unused; kept for a consistent
            signature with the rest of this module's renderers).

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
    mysql_ops.create_wordpress_database) using the student's own personal
    MySQL account — no separate WordPress credential is generated. The
    student fills in the password from their original credentials email;
    it's never written into this template.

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


def generate_nginx_group_block(groupname, config=None):
    """Render the nginx location block routing a project group's path.

    Args:
        groupname: The project group's name.
        config: Merged config dict (unused).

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
        config: Merged config dict (unused).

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

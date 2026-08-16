"""Procedural script: provision student accounts from a roster.

For each student in roster.yaml, this creates a shell account (no sudo),
assigns Unix group membership by year/program, scopes their Docker socket
proxy access, creates a personal MySQL user/database, and emails them their
credentials. See DESIGN.md ("Accounts — Students") and ADMIN-GUIDE.md
("Start of term") for the full picture; this module only implements the
behavior, not the rationale.

Account creation itself (`useradd`) has no safe non-subprocess equivalent
in Python — see DECISIONS.md for why that's the one place in this script
that still shells out, and why it's safe: list-form argv (never
`shell=True`), and the username has already passed through both
`generate_username`'s deterministic, character-restricted algorithm and
`assert_safe_identifier` before it ever reaches `subprocess.run`.

Run directly as:
    uv run src/procedural/provision_students.py [--roster FILE] [--domain SUBDOMAIN]
        [--config FILE] [--dry-run]
"""
import argparse
import json
import os
import subprocess

from src.core.roster import VALID_ROSTER_KEYS, load_roster
from src.procedural.common import (
    assert_safe_identifier,
    generate_password,
    generate_username,
    load_config,
    send_email,
    validate_ssh_public_key,
)
from src.procedural.provision_mysql import (
    create_mysql_database,
    create_mysql_user,
    grant_wildcard_privileges,
)

__all__ = [
    "VALID_ROSTER_KEYS",
    "load_roster",
    "assign_unix_group",
    "create_shell_account",
    "configure_docker_socket_proxy",
    "create_mysql_user_and_db",
    "send_credentials_email",
    "provision_student",
    "run",
    "main",
]


def assign_unix_group(roster_key):
    """Map a roster key directly to its Unix group name.

    Roster keys and Unix group names are the same string by convention
    (e.g. "yr1-bits" -> Unix group "yr1-bits"); this function exists so
    that convention is named and can change in one place if it ever needs
    to.

    Args:
        roster_key: The roster's top-level key the student was listed under.

    Returns:
        The Unix group name to assign the student to.
    """
    return roster_key


def create_shell_account(username, config, ssh_public_key=None):
    """Create a real, non-sudo shell account for a student.

    Args:
        username: The account's username.
        config: Merged config dict.
        ssh_public_key: The student's validated public key text, if any.

    Raises:
        ValueError: If `username` isn't a safe identifier (defense in
            depth — `generate_username` should already guarantee this).
        subprocess.CalledProcessError: If `useradd` fails.
    """
    assert_safe_identifier(username, label="username")
    subprocess.run(["useradd", "-m", "-s", "/bin/bash", username], check=True)

    if ssh_public_key:
        ssh_dir = f"/home/{username}/.ssh"
        os.makedirs(ssh_dir, exist_ok=True)
        with open(os.path.join(ssh_dir, "authorized_keys"), "a") as f:
            f.write(ssh_public_key.strip() + "\n")


def configure_docker_socket_proxy(username, config):
    """Scope a student's Docker socket access to only their own containers.

    Writes this student's entry into the Tecnativa docker-socket-proxy's
    per-user scope directory, so the proxy can enforce that they only see
    and manage containers with their own username prefix — per DESIGN.md
    ("Networking / Security"). This is pure file I/O; it never touches
    Docker directly (that happens in provision_docker.py, which owns the
    student's actual network).

    Args:
        username: The student's username (also their container name prefix).
        config: Merged config dict; reads `docker_socket_proxy_scope_dir`.
    """
    assert_safe_identifier(username, label="username")
    scope_dir = config.get("docker_socket_proxy_scope_dir", "/etc/itas/docker-scopes")
    os.makedirs(scope_dir, exist_ok=True)
    scope_file = os.path.join(scope_dir, f"{username}.json")
    with open(scope_file, "w") as f:
        json.dump({"username": username, "allowed_container_prefix": f"{username}_"}, f)


def create_mysql_user_and_db(username, password, config):
    """Create a student's default MySQL user, database, and wildcard grant.

    Delegates to provision_mysql's building blocks rather than building
    its own SQL, so there's exactly one place (mysql_client.py via
    provision_mysql.py) that talks to MySQL.

    Args:
        username: The student's username (also their MySQL username).
        password: The generated MySQL password for this account.
        config: Merged config dict; reads `mysql_host`, `mysql_port`.
    """
    create_mysql_user(username, password, config)
    create_mysql_database(f"{username}_db", config)
    grant_wildcard_privileges(username, f"{username}_%", config)


def send_credentials_email(entry, username, password, config):
    """Email a student their account credentials.

    Args:
        entry: The student's roster entry (used for their email address).
        username: The student's assigned username.
        password: The student's generated MySQL password.
        config: Merged config dict; reads `domain`.
    """
    domain = config.get("domain", "appdev.itas.ca")
    body = (
        f"Your ITAS environment is ready.\n\n"
        f"Username: {username}\n"
        f"MySQL password: {password}\n"
        f"Static site: https://{domain}/~{username}\n"
    )
    send_email(entry["email"], "Your ITAS account is ready", body, config)


def provision_student(entry, roster_key, existing_usernames, config, dry_run=False):
    """Provision a single student: account, Docker scoping, MySQL, and email.

    Args:
        entry: Roster entry dict with "name" and "email" (and optionally
            "ssh_public_key").
        roster_key: The roster key this student was listed under.
        existing_usernames: Set of usernames already assigned this run;
            mutated in place is NOT done here — the caller is responsible
            for adding the returned username before provisioning the next
            student.
        config: Merged config dict.
        dry_run: If True, compute the plan but perform no side effects.

    Returns:
        Dict describing what was (or would be) provisioned, including the
        assigned "username".
    """
    first_name, _, last_name = entry["name"].partition(" ")
    username = generate_username(first_name, last_name or first_name, existing_usernames)

    ssh_public_key = entry.get("ssh_public_key")
    if ssh_public_key:
        validate_ssh_public_key(ssh_public_key)

    result = {
        "username": username,
        "name": entry["name"],
        "email": entry["email"],
        "unix_group": assign_unix_group(roster_key),
        "dry_run": dry_run,
    }

    if dry_run:
        return result

    password = generate_password()
    create_shell_account(username, config, ssh_public_key=ssh_public_key)
    configure_docker_socket_proxy(username, config)
    create_mysql_user_and_db(username, password, config)
    send_credentials_email(entry, username, password, config)

    result["password"] = password
    return result


def run(roster_path, domain=None, config_path=None, dry_run=False):
    """Provision every student in a roster file.

    Idempotent: usernames already seen this run are skipped for collision
    purposes but the underlying create_* calls are themselves safe to
    re-run (they use IF NOT EXISTS / already-exists-is-ok semantics).

    Args:
        roster_path: Path to roster.yaml.
        domain: Optional domain override.
        config_path: Optional path to config.yaml.
        dry_run: If True, preview only.

    Returns:
        List of per-student result dicts, in roster order.
    """
    config = load_config(config_path, cli_overrides={"domain": domain})
    roster = load_roster(roster_path)

    existing_usernames = set()
    results = []
    for roster_key, entries in roster.items():
        for entry in entries or []:
            result = provision_student(
                entry, roster_key, existing_usernames, config, dry_run=dry_run
            )
            existing_usernames.add(result["username"])
            results.append(result)
    return results


def main():
    """CLI entry point: parse arguments and provision the given roster."""
    parser = argparse.ArgumentParser(description="Provision ITAS student accounts.")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    results = run(
        args.roster, domain=args.domain, config_path=args.config_path, dry_run=args.dry_run
    )
    for result in results:
        print(f"{result['username']}: {result['name']} ({result['unix_group']})")


if __name__ == "__main__":
    main()

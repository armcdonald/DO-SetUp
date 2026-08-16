"""Procedural script: provision teacher/instructor accounts.

Teachers are provisioned separately from students: they get sudo, full
MySQL privileges, and membership in all four Unix groups rather than one.
See DESIGN.md ("Accounts — Teachers"). See DECISIONS.md for why account
creation (`useradd`) is the one place this script still shells out —
there's no safe non-subprocess equivalent — while MySQL access goes
through `src/procedural/mysql_client.py` with parameterized queries.

Run directly as:
    uv run src/procedural/provision_teachers.py [--roster FILE] [--domain SUBDOMAIN]
        [--config FILE] [--dry-run]
"""
import argparse
import os
import subprocess

import yaml

from src.procedural import mysql_client
from src.procedural.common import (
    assert_safe_identifier,
    generate_password,
    load_config,
    send_email,
    validate_ssh_public_key,
)

#: Teachers belong to every Unix group, unlike students who belong to one.
ALL_UNIX_GROUPS = ("yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac")


def load_teacher_roster(path):
    """Load the flat teacher roster YAML file (no group key required).

    Args:
        path: Path to the teacher roster YAML file.

    Returns:
        List of teacher entry dicts, each with "name" and "email".
    """
    with open(path) as f:
        data = yaml.safe_load(f) or {}
    # Accept either a flat list at the top level, or a single "teachers" key.
    if isinstance(data, dict):
        teachers = data.get("teachers", [])
    else:
        teachers = data
    return list(teachers or [])


def create_sudo_shell_account(username, config, ssh_public_key=None):
    """Create a shell account with sudo for a teacher.

    Args:
        username: The teacher's username.
        config: Merged config dict.
        ssh_public_key: The teacher's validated public key text, if any.

    Raises:
        ValueError: If `username` isn't a safe identifier.
        subprocess.CalledProcessError: If `useradd` fails.
    """
    assert_safe_identifier(username, label="username")
    subprocess.run(["useradd", "-m", "-s", "/bin/bash", "-G", "sudo", username], check=True)

    if ssh_public_key:
        ssh_dir = f"/home/{username}/.ssh"
        os.makedirs(ssh_dir, exist_ok=True)
        with open(os.path.join(ssh_dir, "authorized_keys"), "a") as f:
            f.write(ssh_public_key.strip() + "\n")


def grant_full_mysql_privileges(username, password, config):
    """Grant a teacher full MySQL privileges.

    Args:
        username: The teacher's MySQL username.
        password: The generated MySQL password.
        config: Merged config dict; reads `mysql_host`, `mysql_port`.
    """
    mysql_client.execute(
        "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
        (username, "%", password),
        config=config,
    )
    mysql_client.execute(
        "GRANT ALL PRIVILEGES ON *.* TO %s@%s;", (username, "%"), config=config
    )


def send_credentials_email(entry, username, password, config):
    """Email a teacher their account credentials.

    Args:
        entry: The teacher's roster entry (used for their email address).
        username: The teacher's assigned username.
        password: The teacher's generated MySQL password.
        config: Merged config dict.
    """
    body = (
        f"Your ITAS instructor account is ready.\n\n"
        f"Username: {username}\n"
        f"MySQL password: {password}\n"
    )
    send_email(entry["email"], "Your ITAS instructor account is ready", body, config)


def provision_teacher(entry, config, dry_run=False):
    """Provision a single teacher: sudo account, all Unix groups, full MySQL.

    Args:
        entry: Roster entry dict with "name" and "email" (and optionally
            "ssh_public_key").
        config: Merged config dict.
        dry_run: If True, compute the plan but perform no side effects.

    Returns:
        Dict describing what was (or would be) provisioned.
    """
    first_name, _, last_name = entry["name"].partition(" ")
    username = (first_name[0] + (last_name or first_name)).lower()

    ssh_public_key = entry.get("ssh_public_key")
    if ssh_public_key:
        validate_ssh_public_key(ssh_public_key)

    result = {
        "username": username,
        "name": entry["name"],
        "email": entry["email"],
        "sudo": True,
        "unix_groups": list(ALL_UNIX_GROUPS),
        "dry_run": dry_run,
    }

    if dry_run:
        return result

    password = generate_password()
    create_sudo_shell_account(username, config, ssh_public_key=ssh_public_key)
    grant_full_mysql_privileges(username, password, config)
    send_credentials_email(entry, username, password, config)

    result["password"] = password
    return result


def run(roster_path, domain=None, config_path=None, dry_run=False):
    """Provision every teacher in a teacher roster file.

    Args:
        roster_path: Path to the teacher roster YAML file.
        domain: Optional domain override.
        config_path: Optional path to config.yaml.
        dry_run: If True, preview only.

    Returns:
        List of per-teacher result dicts.
    """
    config = load_config(config_path, cli_overrides={"domain": domain})
    teachers = load_teacher_roster(roster_path)
    return [provision_teacher(entry, config, dry_run=dry_run) for entry in teachers]


def main():
    """CLI entry point: parse arguments and provision the given teacher roster."""
    parser = argparse.ArgumentParser(description="Provision ITAS teacher accounts.")
    parser.add_argument("--roster", default="teacher_roster.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    results = run(
        args.roster, domain=args.domain, config_path=args.config_path, dry_run=args.dry_run
    )
    for result in results:
        print(f"{result['username']}: {result['name']} (sudo, all groups)")


if __name__ == "__main__":
    main()

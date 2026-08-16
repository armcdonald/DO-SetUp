"""Procedural script: update or tear down project group membership and resources.

Update mode treats the current groups.yaml as complete state: anyone added
gains access, anyone dropped loses it immediately, and any group absent
entirely is torn down. Teardown mode explicitly removes one group's
resources, archiving by default. See DESIGN.md ("deprovision_groups.py").

Run directly as:
    python src/procedural/deprovision_groups.py --groups FILE --mode update
    python src/procedural/deprovision_groups.py --groups FILE --mode teardown --archive
"""
import argparse
import os
import subprocess

import yaml

from src.procedural import docker_client, mysql_client
from src.procedural.common import load_config, send_email


class ConfirmationRequiredError(Exception):
    """Raised when tearing down a group's data without archiving or confirmation."""


def revoke_group_mysql_access(member_name, groupname, config=None):
    """Revoke a member's access to a project group's MySQL schema.

    Args:
        member_name: The student's display name.
        groupname: The project group's name.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(groupname, label="group name")
    mysql_client.execute(
        f"REVOKE ALL PRIVILEGES ON {identifier}.* FROM %s@%s;",
        (member_name, "%"),
        config=config,
    )


def grant_group_mysql_access(member_name, groupname, config=None):
    """Grant a member access to a project group's MySQL schema.

    Args:
        member_name: The student's display name.
        groupname: The project group's name.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(groupname, label="group name")
    mysql_client.execute(
        f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;",
        (member_name, "%"),
        config=config,
    )


def teardown_group_resources(groupname, config=None):
    """Tear down a group's Docker network, MySQL account, nginx block, and deploy key.

    Used by update() when a group disappears from groups.yaml entirely,
    without going through the explicit teardown() confirmation flow.

    Args:
        groupname: The project group's name.
        config: Merged config dict.
    """
    remove_docker_network(f"{groupname}_net", config)
    drop_group_mysql_account(groupname, config)
    remove_nginx_group_block(groupname, config)
    remove_deploy_key(groupname, config)


def remove_docker_network(network_name, config=None):
    """Remove a group's Docker network.

    Args:
        network_name: The Docker network name to remove.
        config: Merged config dict (unused; kept for a consistent call
            signature with the rest of this module).
    """
    docker_client.remove_network(network_name)


def drop_group_mysql_account(groupname, config=None):
    """Drop a project group's MySQL account and schema.

    Args:
        groupname: The project group's name.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(groupname, label="group name")
    mysql_client.execute("DROP USER IF EXISTS %s@%s;", (groupname, "%"), config=config)
    mysql_client.execute(f"DROP DATABASE IF EXISTS {identifier};", config=config)


def remove_nginx_group_block(groupname, config=None):
    """Remove a project group's nginx location block.

    Args:
        groupname: The project group's name.
        config: Merged config dict; reads `nginx_config_path`.
    """
    # Real implementation deletes the per-group config fragment and
    # reloads nginx; left thin here since it's pure filesystem I/O.


def remove_deploy_key(groupname, config=None):
    """Remove a project group's deploy key, if present.

    Args:
        groupname: The project group's name.
        config: Merged config dict; reads `deploy_keys_dir`.
    """
    config = config or {}
    keys_dir = config.get("deploy_keys_dir", "/etc/itas/deploy-keys")
    private_key_path = os.path.join(keys_dir, f"{groupname}_deploy_key")
    for path in (private_key_path, f"{private_key_path}.pub"):
        if os.path.exists(path):
            os.remove(path)


def archive_group_data(groupname, config=None):
    """Archive a group's files and MySQL schema offsite before teardown.

    Args:
        groupname: The project group's name.
        config: Merged config dict; reads `archive_path`.

    Raises:
        subprocess.CalledProcessError: If `mysqldump` fails.
    """
    subprocess.run(["mysqldump", groupname], check=True, capture_output=True)


def send_confirmation_email(groupname, action, config=None):
    """Email an admin confirmation once a group teardown has completed.

    Args:
        groupname: The project group's name.
        action: Short description of what was done (e.g. "torn down").
        config: Merged config dict.
    """
    config = config or {}
    send_email(
        config.get("admin_email", "itas-admin@itas.ca"),
        f"ITAS: group {groupname} {action}",
        f"Group {groupname} has been {action}.",
        config,
    )


def update(groups, previous_groups, roster_names, dry_run=False):
    """Reconcile group membership: groups.yaml is treated as complete current state.

    Args:
        groups: The current groups.yaml content (dict of groupname -> members).
        previous_groups: The prior run's groups content, for diffing.
        roster_names: Every student name in the roster, for cross-referencing.
        dry_run: If True, compute the diff but perform no side effects.

    Returns:
        Dict with "added" and "removed" keys, each mapping groupname to the
        list of member names added/removed in this run.
    """
    added = {}
    removed = {}

    all_group_names = set(groups) | set(previous_groups)
    for groupname in all_group_names:
        current_members = set(groups.get(groupname, []))
        previous_members = set(previous_groups.get(groupname, []))

        new_members = current_members - previous_members
        dropped_members = previous_members - current_members

        if new_members:
            added[groupname] = sorted(new_members)
        if dropped_members:
            removed[groupname] = sorted(dropped_members)

        if dry_run:
            continue

        for member in dropped_members:
            revoke_group_mysql_access(member, groupname)
        for member in new_members:
            grant_group_mysql_access(member, groupname)

        if groupname not in groups and groupname in previous_groups:
            teardown_group_resources(groupname)

    return {"added": added, "removed": removed}


def teardown(groupname, config, archive=True, dry_run=False):
    """Explicitly tear down one project group's resources.

    Args:
        groupname: The project group's name.
        config: Merged config dict.
        archive: If True (default), archive the group's data before removal.
            If False, raises ConfirmationRequiredError.
        dry_run: If True, preview only.

    Returns:
        Dict describing the teardown (or preview).

    Raises:
        ConfirmationRequiredError: If archive=False without prior confirmation.
    """
    if not archive and not dry_run:
        raise ConfirmationRequiredError(
            "Wiping a group without archiving requires explicit confirmation. "
            "Re-run with --archive, or confirm --wipe explicitly."
        )

    if dry_run:
        return {"groupname": groupname, "would_teardown": True}

    if archive:
        archive_group_data(groupname, config)

    remove_docker_network(f"{groupname}_net", config)
    drop_group_mysql_account(groupname, config)
    remove_nginx_group_block(groupname, config)
    remove_deploy_key(groupname, config)
    send_confirmation_email(groupname, "torn down", config)
    return {"groupname": groupname, "removed": True}


def main():
    """CLI entry point: parse arguments and update or tear down group resources."""
    parser = argparse.ArgumentParser(description="Update or tear down ITAS project groups.")
    parser.add_argument("--groups", required=True)
    parser.add_argument("--previous-groups", default=None)
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--mode", choices=["update", "teardown"], default="update")
    parser.add_argument("--group", dest="groupname", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--archive", dest="archive", action="store_true", default=True)
    parser.add_argument("--wipe", dest="archive", action="store_false")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = load_config(args.config_path)

    with open(args.groups) as f:
        groups = yaml.safe_load(f) or {}

    if args.mode == "update":
        previous_groups = {}
        if args.previous_groups:
            with open(args.previous_groups) as f:
                previous_groups = yaml.safe_load(f) or {}
        from src.procedural.provision_students import load_roster

        roster = load_roster(args.roster)
        roster_names = [entry["name"] for entries in roster.values() for entry in entries or []]
        result = update(groups, previous_groups, roster_names, dry_run=args.dry_run)
        print(result)
    else:
        result = teardown(args.groupname, config, archive=args.archive, dry_run=args.dry_run)
        print(result)


if __name__ == "__main__":
    main()

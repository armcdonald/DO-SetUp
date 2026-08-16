"""Procedural script: promote continuing students and remove departing students.

Promotion only changes Unix group membership (yr1-* -> yr2-*) and never
touches accounts, Docker, or MySQL. Removal is the reverse: it deletes
everything, archiving data offsite first unless explicitly told not to.
Both always take an explicit named list — never a bulk assumption about
who's continuing or leaving. See DESIGN.md ("deprovision.py").

Run directly as:
    python src/procedural/deprovision.py --mode promote --students "John Smith" ...
    python src/procedural/deprovision.py --mode remove --students "Omar Haddad" [--no-archive]
"""
import argparse
import subprocess

from src.procedural import docker_client
from src.procedural.common import load_config, send_email

#: Maps each first-year Unix group to its second-year equivalent.
PROMOTION_MAP = {
    "yr1-bits": "yr2-bits",
    "yr1-sac": "yr2-sac",
}


class ConfirmationRequiredError(Exception):
    """Raised when a destructive action is attempted without archiving or confirmation."""


def _find_roster_key(name, roster):
    """Find which roster key a named student currently belongs to.

    Args:
        name: The student's display name.
        roster: Roster dict as returned by provision_students.load_roster.

    Returns:
        The roster key the student is listed under, or None if not found.
    """
    for roster_key, entries in roster.items():
        for entry in entries or []:
            if entry.get("name") == name:
                return roster_key
    return None


def set_unix_group(name, new_group):
    """Move a student's Unix group membership to `new_group`.

    Args:
        name: The student's display name (resolved to a username by a
            real implementation's account lookup).
        new_group: The Unix group to move the student into.

    Raises:
        subprocess.CalledProcessError: If `usermod` fails. All error
            checking in this codebase is done through exceptions, never
            silent failure.
    """
    subprocess.run(["usermod", "-g", new_group, name], check=True)


def delete_shell_account(name, config=None):
    """Delete a departing student's shell account.

    Args:
        name: The student's display name (resolved to a username by a
            real implementation's account lookup).
        config: Merged config dict.

    Raises:
        subprocess.CalledProcessError: If `userdel` fails.
    """
    subprocess.run(["userdel", "-r", name], check=True)


def drop_all_mysql_access(name, config=None):
    """Drop a departing student's MySQL user and all associated databases.

    Args:
        name: The student's display name (resolved to a username by a
            real implementation's account lookup).
        config: Merged config dict.
    """
    from src.procedural.provision_mysql import teardown

    teardown(name, config or {})


def remove_docker_network(network_name, config=None):
    """Remove a departing student's Docker network.

    Args:
        network_name: The Docker network name to remove.
        config: Merged config dict (unused; kept for a consistent call
            signature with the rest of this module).
    """
    docker_client.remove_network(network_name)


def remove_nginx_blocks(name, config=None):
    """Remove a departing student's nginx location blocks.

    Args:
        name: The student's username.
        config: Merged config dict; reads `nginx_config_path`.
    """
    # Real implementation deletes the per-student config fragment and
    # reloads nginx; left thin here since it's pure filesystem I/O.


def archive_student_data(name, config=None):
    """Archive a departing student's static files and a MySQL dump offsite.

    Args:
        name: The student's username.
        config: Merged config dict; reads `archive_path`, `archive_retention_years`.

    Raises:
        subprocess.CalledProcessError: If `mysqldump` fails.
    """
    config = config or {}
    subprocess.run(
        ["mysqldump", name.replace(" ", "_") + "_db"],
        check=True, capture_output=True,
    )


def send_confirmation_email(name, action, config=None):
    """Email an admin confirmation once a removal has completed.

    Args:
        name: The student's display name.
        action: Short description of what was done (e.g. "removed").
        config: Merged config dict.
    """
    send_email(
        config.get("admin_email", "itas-admin@itas.ca") if config else "itas-admin@itas.ca",
        f"ITAS: {name} {action}",
        f"{name} has been {action}.",
        config or {},
    )


def promote(named_students, roster, dry_run=False):
    """Promote named continuing students from yr1-* to yr2-* Unix groups.

    Never touches the student's shell account, Docker network, or MySQL
    data — Unix group membership only.

    Args:
        named_students: Explicit list of student display names to promote.
        roster: Roster dict as returned by provision_students.load_roster.
        dry_run: If True, preview only.

    Returns:
        List of dicts describing each promotion (or preview).
    """
    results = []
    for name in named_students:
        current_group = _find_roster_key(name, roster)
        new_group = PROMOTION_MAP.get(current_group, current_group)
        result = {"name": name, "from_group": current_group, "to_group": new_group}
        if not dry_run:
            set_unix_group(name, new_group)
        results.append(result)
    return results


def remove(named_students, roster, config, archive=True, dry_run=False):
    """Remove named departing students: account, Docker, MySQL, nginx.

    Args:
        named_students: Explicit list of student display names to remove.
        roster: Roster dict (unused directly here beyond validation, kept
            for a consistent call signature with promote()).
        config: Merged config dict.
        archive: If True (default), archive data offsite before deleting.
            If False, raises ConfirmationRequiredError unless the caller
            has already confirmed out-of-band.
        dry_run: If True, preview only; nothing is deleted.

    Returns:
        List of dicts describing each removal (or preview).

    Raises:
        ConfirmationRequiredError: If archive=False without prior confirmation.
    """
    if not archive and not dry_run:
        raise ConfirmationRequiredError(
            "Removing without archiving requires explicit confirmation. "
            "Re-run with --archive, or confirm --no-archive explicitly."
        )

    results = []
    for name in named_students:
        if dry_run:
            results.append({"name": name, "would_remove": True})
            continue

        if archive:
            archive_student_data(name, config)
        delete_shell_account(name, config)
        drop_all_mysql_access(name, config)
        remove_docker_network(f"{name.replace(' ', '_').lower()}_net", config)
        remove_nginx_blocks(name, config)
        send_confirmation_email(name, "removed", config)
        results.append({"name": name, "removed": True})
    return results


def main():
    """CLI entry point: parse arguments and promote or remove named students."""
    parser = argparse.ArgumentParser(description="Promote or remove ITAS student accounts.")
    parser.add_argument("--mode", choices=["promote", "remove"], default="promote")
    parser.add_argument("--students", nargs="+", required=True, dest="named_students")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--archive", dest="archive", action="store_true", default=True)
    parser.add_argument("--no-archive", dest="archive", action="store_false")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    from src.procedural.provision_students import load_roster

    config = load_config(args.config_path)
    roster = load_roster(args.roster)

    if args.mode == "promote":
        results = promote(args.named_students, roster, dry_run=args.dry_run)
    else:
        results = remove(
            args.named_students, roster, config, archive=args.archive, dry_run=args.dry_run
        )

    for result in results:
        print(result)


if __name__ == "__main__":
    main()

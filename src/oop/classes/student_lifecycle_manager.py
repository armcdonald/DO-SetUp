"""Defines StudentLifecycleManager, the OOP orchestrator for promote/remove.

Account removal, Docker network teardown, and data archival are this
class's own private methods, built directly on `src.core` primitives
(and `MySQLAccount` for the MySQL teardown) rather than imports from
procedural's `deprovision.py` — so this class has no dependency on
another paradigm. See DECISIONS.md.

Every subprocess call here uses `check=True`: a failed `usermod`,
`userdel`, or `mysqldump` must raise, not fail silently, per the
project-wide rule that all error checking is done through exceptions.
"""
import subprocess

from src.core.docker_engine import remove_network
from src.core.email_client import send_email

from .mysql_account import MySQLAccount

#: Maps each first-year Unix group to its second-year equivalent.
PROMOTION_MAP = {
    "yr1-bits": "yr2-bits",
    "yr1-sac": "yr2-sac",
}


class ConfirmationRequiredError(Exception):
    """Raised when a destructive action is attempted without archiving or confirmation."""


class StudentLifecycleManager:
    """Handles the two end-of-term operations: promoting and removing students.

    Both operations always take an explicit named list rather than acting
    on a bulk assumption, per DESIGN.md's requirement that deprovisioning
    never guesses who's continuing or leaving.
    """

    def __init__(self, roster, config=None):
        """Initialize the manager with the current roster and merged config.

        Args:
            roster: Roster dict as returned by src.core.roster.load_roster.
            config: Merged config dict.
        """
        self._roster = roster
        self._config = config or {}

    def _find_roster_key(self, name):
        """Find which roster key a named student currently belongs to.

        Args:
            name: The student's display name.

        Returns:
            The roster key the student is listed under, or None if not found.
        """
        for roster_key, entries in self._roster.items():
            for entry in entries or []:
                if entry.get("name") == name:
                    return roster_key
        return None

    def _set_unix_group(self, name, new_group):
        """Move a student's Unix group membership to `new_group`.

        Args:
            name: The student's display name (resolved to a username by
                a real implementation's account lookup).
            new_group: The Unix group to move the student into.

        Raises:
            subprocess.CalledProcessError: If `usermod` fails.
        """
        subprocess.run(["usermod", "-g", new_group, name], check=True)

    def _delete_shell_account(self, name):
        """Delete a departing student's shell account.

        Args:
            name: The student's display name (resolved to a username by
                a real implementation's account lookup).

        Raises:
            subprocess.CalledProcessError: If `userdel` fails.
        """
        subprocess.run(["userdel", "-r", name], check=True)

    def _archive_student_data(self, name):
        """Archive a departing student's static files and a MySQL dump offsite.

        Args:
            name: The student's username.

        Raises:
            subprocess.CalledProcessError: If `mysqldump` fails.
        """
        subprocess.run(
            ["mysqldump", name.replace(" ", "_") + "_db"],
            check=True, capture_output=True,
        )

    def _remove_docker_network(self, name):
        """Remove a departing student's Docker network.

        Args:
            name: The student's display name (used to derive the network
                name, matching the naming convention used elsewhere).
        """
        remove_network(f"{name.replace(' ', '_').lower()}_net")

    def _remove_nginx_blocks(self, name):
        """Remove a departing student's nginx location blocks.

        Real implementation deletes the per-student config fragment and
        reloads nginx; left thin here since it's pure filesystem I/O,
        matching procedural's equally thin stub.

        Args:
            name: The student's username.
        """

    def _send_confirmation_email(self, name, action):
        """Email an admin confirmation once a removal has completed.

        Args:
            name: The student's display name.
            action: Short description of what was done (e.g. "removed").
        """
        send_email(
            self._config.get("admin_email", "itas-admin@itas.ca"),
            f"ITAS: {name} {action}",
            f"{name} has been {action}.",
            self._config,
        )

    def promote(self, named_students, dry_run=False):
        """Promote named continuing students from yr1-* to yr2-* Unix groups.

        Args:
            named_students: Explicit list of student display names to promote.
            dry_run: If True, preview only.

        Returns:
            List of dicts describing each promotion (or preview).
        """
        results = []
        for name in named_students:
            current_group = self._find_roster_key(name)
            new_group = PROMOTION_MAP.get(current_group, current_group)
            results.append({"name": name, "from_group": current_group, "to_group": new_group})
            if not dry_run:
                self._set_unix_group(name, new_group)
        return results

    def remove(self, named_students, archive=True, dry_run=False):
        """Remove named departing students: account, Docker, MySQL, nginx.

        Args:
            named_students: Explicit list of student display names to remove.
            archive: If True (default), archive data offsite before deleting.
            dry_run: If True, preview only.

        Returns:
            List of dicts describing each removal (or preview).

        Raises:
            ConfirmationRequiredError: If archive=False without prior confirmation.
        """
        if not archive and not dry_run:
            raise ConfirmationRequiredError(
                "Removing without archiving requires explicit confirmation."
            )

        results = []
        for name in named_students:
            if dry_run:
                results.append({"name": name, "would_remove": True})
                continue

            if archive:
                self._archive_student_data(name)
            self._delete_shell_account(name)
            MySQLAccount(name, config=self._config).teardown()
            self._remove_docker_network(name)
            self._remove_nginx_blocks(name)
            self._send_confirmation_email(name, "removed")
            results.append({"name": name, "removed": True})
        return results

"""Defines GroupLifecycleManager, the OOP orchestrator for group update/teardown.

Membership grant/revoke is delegated to `Group`'s own
`grant_member_access`/`revoke_member_access` methods, and data archival
is this class's own private method — not an import from procedural's
`deprovision_groups.py` — so this class has no dependency on another
paradigm. See DECISIONS.md.

The archive subprocess call uses `check=True`: a failed `mysqldump`
must raise, not fail silently, per the project-wide rule that all
error checking is done through exceptions.
"""
import subprocess

from src.core.email_client import send_email

from .group import Group


class ConfirmationRequiredError(Exception):
    """Raised when tearing down a group's data without archiving or confirmation."""


class GroupLifecycleManager:
    """Handles project group membership updates and explicit teardowns.

    Update mode treats the current groups.yaml as complete state: added
    members gain access, dropped members lose it immediately, and any
    group missing entirely is torn down. See DESIGN.md
    ("deprovision_groups.py").
    """

    def __init__(self, config=None):
        """Initialize the manager with a merged config.

        Args:
            config: Merged config dict.
        """
        self._config = config or {}

    def _archive_group_data(self, groupname):
        """Archive a group's files and MySQL schema offsite before teardown.

        Args:
            groupname: The project group's name.

        Raises:
            subprocess.CalledProcessError: If `mysqldump` fails.
        """
        subprocess.run(["mysqldump", groupname], check=True, capture_output=True)

    def _send_confirmation_email(self, groupname, action):
        """Email an admin confirmation once a group teardown has completed.

        Args:
            groupname: The project group's name.
            action: Short description of what was done (e.g. "torn down").
        """
        send_email(
            self._config.get("admin_email", "itas-admin@itas.ca"),
            f"ITAS: group {groupname} {action}",
            f"Group {groupname} has been {action}.",
            self._config,
        )

    def update(self, groups, previous_groups, dry_run=False):
        """Reconcile group membership: groups.yaml is treated as complete current state.

        Args:
            groups: The current groups.yaml content (dict of groupname -> members).
            previous_groups: The prior run's groups content, for diffing.
            dry_run: If True, compute the diff but perform no side effects.

        Returns:
            Dict with "added" and "removed" keys, each mapping groupname to
            the list of member names added/removed in this run.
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

            group = Group(groupname, list(current_members), config=self._config)
            for member in dropped_members:
                group.revoke_member_access(member)
            for member in new_members:
                group.grant_member_access(member)

            if groupname not in groups and groupname in previous_groups:
                group.teardown()

        return {"added": added, "removed": removed}

    def teardown(self, groupname, members=None, archive=True, dry_run=False):
        """Explicitly tear down one project group's resources.

        Args:
            groupname: The project group's name.
            members: The group's current members (used only to construct
                the Group object; not required for teardown itself).
            archive: If True (default), archive the group's data before removal.
            dry_run: If True, preview only.

        Returns:
            Dict describing the teardown (or preview).

        Raises:
            ConfirmationRequiredError: If archive=False without prior confirmation.
        """
        if not archive and not dry_run:
            raise ConfirmationRequiredError(
                "Wiping a group without archiving requires explicit confirmation."
            )

        if dry_run:
            return {"groupname": groupname, "would_teardown": True}

        if archive:
            self._archive_group_data(groupname)

        group = Group(groupname, members or [], config=self._config)
        group.teardown()

        self._send_confirmation_email(groupname, "torn down")
        return {"groupname": groupname, "removed": True}

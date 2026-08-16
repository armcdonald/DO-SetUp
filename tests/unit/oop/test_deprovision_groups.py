"""unittest cases for the GroupLifecycleManager class (update/teardown).

External effects (MySQL grants, Docker networks, nginx blocks, deploy
keys, email) are mocked as private/public methods on Group and
GroupLifecycleManager themselves, since both now own that business
logic directly rather than delegating to another paradigm's script —
see DECISIONS.md. Note that Group.grant_member_access/
revoke_member_access no longer take a groupname argument (it's implicit
in the Group instance), so assertions check the member name only.
"""
import unittest
from unittest.mock import patch

from src.oop.classes import Group, GroupLifecycleManager
from src.oop.classes.group_lifecycle_manager import ConfirmationRequiredError

PREVIOUS_GROUPS = {
    "pez": ["John Smith", "Jane Doe", "Karen Patel"],
    "pass": ["Allan Jones", "Priya Nair"],
    "flux": ["Karen Patel"],
}

CURRENT_GROUPS = {
    "pez": ["John Smith", "Jane Doe"],
    "pass": ["Allan Jones", "Priya Nair", "Jane Doe"],
}


class TestUpdate(unittest.TestCase):
    """Tests for GroupLifecycleManager.update.

    Every non-dry-run scenario patches the full set of side-effecting
    collaborators (grant, revoke, and Group.teardown's dependencies)
    since a single update() call reconciles every group in the diff.
    """

    @patch.object(Group, "_remove_deploy_key")
    @patch.object(Group, "_remove_nginx_block")
    @patch.object(Group, "_drop_mysql_account")
    @patch("src.oop.classes.docker_network.remove_network")
    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "revoke_member_access")
    def test_member_removed_from_group_loses_mysql_access_immediately(
        self, mock_revoke, mock_grant, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key
    ):
        """A member dropped from a group loses that group's MySQL access right away."""
        manager = GroupLifecycleManager()
        manager.update(CURRENT_GROUPS, PREVIOUS_GROUPS)
        mock_revoke.assert_any_call("Karen Patel")

    @patch.object(Group, "_remove_deploy_key")
    @patch.object(Group, "_remove_nginx_block")
    @patch.object(Group, "_drop_mysql_account")
    @patch("src.oop.classes.docker_network.remove_network")
    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "revoke_member_access")
    def test_new_member_gains_access(
        self, mock_revoke, mock_grant, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key
    ):
        """A newly added member gains access to that group's MySQL schema."""
        manager = GroupLifecycleManager()
        manager.update(CURRENT_GROUPS, PREVIOUS_GROUPS)
        mock_grant.assert_any_call("Jane Doe")

    @patch.object(Group, "_remove_deploy_key")
    @patch.object(Group, "_remove_nginx_block")
    @patch.object(Group, "_drop_mysql_account")
    @patch("src.oop.classes.docker_network.remove_network")
    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "revoke_member_access")
    def test_group_absent_from_current_file_is_torn_down(
        self, mock_revoke, mock_grant, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key
    ):
        """A group present before but missing entirely now is torn down automatically."""
        # "flux" existed in PREVIOUS_GROUPS but is absent from CURRENT_GROUPS entirely
        manager = GroupLifecycleManager()
        manager.update(CURRENT_GROUPS, PREVIOUS_GROUPS)
        mock_remove_net.assert_any_call("flux_net")

    def test_groups_yaml_treated_as_complete_current_state(self):
        """The diff between current and previous groups reports adds and removes correctly.

        Uses dry_run=True since this test only cares about the reported
        diff, not the side effects (which are covered by the other tests
        in this class).
        """
        manager = GroupLifecycleManager()
        result = manager.update(CURRENT_GROUPS, PREVIOUS_GROUPS, dry_run=True)
        self.assertIn("Karen Patel", result["removed"].get("pez", []))
        self.assertIn("Jane Doe", result["added"].get("pass", []))


class TestTeardown(unittest.TestCase):
    """Tests for GroupLifecycleManager.teardown."""

    @patch.object(GroupLifecycleManager, "_send_confirmation_email")
    @patch.object(Group, "_remove_deploy_key")
    @patch.object(Group, "_remove_nginx_block")
    @patch.object(Group, "_drop_mysql_account")
    @patch("src.oop.classes.docker_network.remove_network")
    @patch.object(GroupLifecycleManager, "_archive_group_data")
    def test_archives_by_default_before_teardown(
        self, mock_archive, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key, mock_email
    ):
        """Teardown archives the group's data before removing its resources."""
        manager = GroupLifecycleManager()
        manager.teardown("pez", members=["John Smith"])
        mock_archive.assert_called_once()
        mock_remove_net.assert_called_once_with("pez_net")

    def test_wipe_without_archive_requires_confirmation(self):
        """Tearing down with archive=False refuses to proceed without confirmation."""
        manager = GroupLifecycleManager()
        with self.assertRaises(ConfirmationRequiredError):
            manager.teardown("pez", archive=False)


if __name__ == "__main__":
    unittest.main()

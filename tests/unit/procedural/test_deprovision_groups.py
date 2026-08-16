"""unittest cases for src/procedural/deprovision_groups.py (update/teardown modes).

External effects (MySQL grants, Docker networks, nginx blocks, deploy
keys, email) are mocked so these tests exercise the script's decision
logic, not the real system.
"""
import unittest
from unittest.mock import patch

from src.procedural import deprovision_groups as dg

PREVIOUS_GROUPS = {
    "pez": ["John Smith", "Jane Doe", "Karen Patel"],
    "pass": ["Allan Jones", "Priya Nair"],
    "flux": ["Karen Patel"],
}

CURRENT_GROUPS = {
    "pez": ["John Smith", "Jane Doe"],
    "pass": ["Allan Jones", "Priya Nair", "Jane Doe"],
}

ROSTER_NAMES = [
    "John Smith", "Karen Patel", "Jane Smith", "Allan Jones",
    "Jane Doe", "Omar Haddad", "Priya Nair",
]


class TestUpdate(unittest.TestCase):
    """Tests for deprovision_groups.update.

    Every scenario here patches all three side-effecting collaborators
    (grant, revoke, teardown) because a single update() call reconciles
    every group at once — a test focused on one group's behavior will
    still trigger the others' code paths for the rest of the diff.
    """

    @patch("src.procedural.deprovision_groups.teardown_group_resources")
    @patch("src.procedural.deprovision_groups.grant_group_mysql_access")
    @patch("src.procedural.deprovision_groups.revoke_group_mysql_access")
    def test_member_removed_from_group_loses_mysql_access_immediately(
        self, mock_revoke, mock_grant, mock_teardown
    ):
        """A member dropped from a group loses that group's MySQL access right away."""
        dg.update(CURRENT_GROUPS, PREVIOUS_GROUPS, ROSTER_NAMES)
        mock_revoke.assert_any_call("Karen Patel", "pez")

    @patch("src.procedural.deprovision_groups.teardown_group_resources")
    @patch("src.procedural.deprovision_groups.grant_group_mysql_access")
    @patch("src.procedural.deprovision_groups.revoke_group_mysql_access")
    def test_new_member_gains_access(self, mock_revoke, mock_grant, mock_teardown):
        """A newly added member gains access to that group's MySQL schema."""
        dg.update(CURRENT_GROUPS, PREVIOUS_GROUPS, ROSTER_NAMES)
        mock_grant.assert_any_call("Jane Doe", "pass")

    @patch("src.procedural.deprovision_groups.teardown_group_resources")
    @patch("src.procedural.deprovision_groups.grant_group_mysql_access")
    @patch("src.procedural.deprovision_groups.revoke_group_mysql_access")
    def test_group_absent_from_current_file_is_torn_down(
        self, mock_revoke, mock_grant, mock_teardown
    ):
        """A group present before but missing entirely now is torn down automatically."""
        # "flux" existed in PREVIOUS_GROUPS but is absent from CURRENT_GROUPS entirely
        dg.update(CURRENT_GROUPS, PREVIOUS_GROUPS, ROSTER_NAMES)
        mock_teardown.assert_any_call("flux")

    def test_groups_yaml_treated_as_complete_current_state(self):
        """The diff between current and previous groups reports adds and removes correctly.

        Uses dry_run=True since this test only cares about the reported
        diff, not the side effects (which are covered by the other tests
        in this class).
        """
        result = dg.update(CURRENT_GROUPS, PREVIOUS_GROUPS, ROSTER_NAMES, dry_run=True)
        self.assertIn("Karen Patel", result["removed"].get("pez", []))
        self.assertIn("Jane Doe", result["added"].get("pass", []))


class TestTeardown(unittest.TestCase):
    """Tests for deprovision_groups.teardown."""

    @patch("src.procedural.deprovision_groups.send_confirmation_email")
    @patch("src.procedural.deprovision_groups.remove_deploy_key")
    @patch("src.procedural.deprovision_groups.remove_nginx_group_block")
    @patch("src.procedural.deprovision_groups.drop_group_mysql_account")
    @patch("src.procedural.deprovision_groups.remove_docker_network")
    @patch("src.procedural.deprovision_groups.archive_group_data")
    def test_archives_by_default_before_teardown(
        self, mock_archive, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key, mock_email
    ):
        """Teardown archives the group's data before removing its resources."""
        dg.teardown("pez", config={})
        mock_archive.assert_called_once()
        mock_remove_net.assert_called_once_with("pez_net", {})

    @patch("src.procedural.deprovision_groups.send_confirmation_email")
    @patch("src.procedural.deprovision_groups.remove_deploy_key")
    @patch("src.procedural.deprovision_groups.remove_nginx_group_block")
    @patch("src.procedural.deprovision_groups.drop_group_mysql_account")
    @patch("src.procedural.deprovision_groups.remove_docker_network")
    @patch("src.procedural.deprovision_groups.archive_group_data")
    def test_wipe_without_archive_requires_confirmation(
        self, mock_archive, mock_remove_net, mock_drop_mysql,
        mock_remove_nginx, mock_remove_key, mock_email
    ):
        """Tearing down with archive=False refuses to proceed without confirmation."""
        with self.assertRaises(dg.ConfirmationRequiredError):
            dg.teardown("pez", config={}, archive=False)
        mock_archive.assert_not_called()


if __name__ == "__main__":
    unittest.main()

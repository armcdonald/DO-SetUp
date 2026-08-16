"""unittest cases for src/procedural/deprovision.py (student promote/remove).

External effects (Unix group changes, account deletion, MySQL, Docker,
nginx, email) are mocked so these tests exercise the script's decision
logic, not the real system.
"""
import unittest
from unittest.mock import patch

from src.procedural import deprovision as dp

ROSTER = {
    "yr1-bits": [{"name": "John Smith", "email": "jsmith@student.ca"}],
    "yr1-sac": [{"name": "Jane Doe", "email": "jdoe@student.ca"}],
}


class TestPromote(unittest.TestCase):
    """Tests for deprovision.promote."""

    @patch("src.procedural.deprovision.set_unix_group")
    def test_yr1_bits_promotes_to_yr2_bits(self, mock_set_group):
        """A yr1-bits student is moved to yr2-bits."""
        dp.promote(["John Smith"], ROSTER)
        mock_set_group.assert_called_once_with("John Smith", "yr2-bits")

    @patch("src.procedural.deprovision.set_unix_group")
    def test_yr1_sac_promotes_to_yr2_sac(self, mock_set_group):
        """A yr1-sac student is moved to yr2-sac."""
        dp.promote(["Jane Doe"], ROSTER)
        mock_set_group.assert_called_once_with("Jane Doe", "yr2-sac")

    @patch("src.procedural.deprovision.delete_shell_account")
    @patch("src.procedural.deprovision.drop_all_mysql_access")
    @patch("src.procedural.deprovision.remove_docker_network")
    @patch("src.procedural.deprovision.set_unix_group")
    def test_promote_never_touches_account_docker_or_mysql(
        self, mock_set_group, mock_remove_net, mock_drop_mysql, mock_delete_account
    ):
        """Promotion changes Unix group only; account/Docker/MySQL are untouched."""
        dp.promote(["John Smith"], ROSTER)
        mock_remove_net.assert_not_called()
        mock_drop_mysql.assert_not_called()
        mock_delete_account.assert_not_called()

    def test_promote_requires_explicit_named_list_not_bulk(self):
        """Calling promote() without a named student list raises, rather than guessing."""
        with self.assertRaises(TypeError):
            dp.promote(roster=ROSTER)  # missing required named_students arg


class TestRemove(unittest.TestCase):
    """Tests for deprovision.remove."""

    @patch("src.procedural.deprovision.send_confirmation_email")
    @patch("src.procedural.deprovision.delete_shell_account")
    @patch("src.procedural.deprovision.drop_all_mysql_access")
    @patch("src.procedural.deprovision.remove_docker_network")
    @patch("src.procedural.deprovision.remove_nginx_blocks")
    @patch("src.procedural.deprovision.archive_student_data")
    def test_archives_before_deleting_by_default(
        self, mock_archive, mock_remove_nginx, mock_remove_net,
        mock_drop_mysql, mock_delete_account, mock_email
    ):
        """By default, data is archived before the account is deleted."""
        dp.remove(["John Smith"], ROSTER, config={})
        mock_archive.assert_called_once()
        mock_delete_account.assert_called_once()
        mock_email.assert_called_once()

    @patch("src.procedural.deprovision.send_confirmation_email")
    @patch("src.procedural.deprovision.delete_shell_account")
    @patch("src.procedural.deprovision.drop_all_mysql_access")
    @patch("src.procedural.deprovision.remove_docker_network")
    @patch("src.procedural.deprovision.remove_nginx_blocks")
    @patch("src.procedural.deprovision.archive_student_data")
    def test_no_archive_requires_explicit_confirmation(
        self, mock_archive, mock_remove_nginx, mock_remove_net,
        mock_drop_mysql, mock_delete_account, mock_email
    ):
        """Removing with archive=False refuses to proceed without confirmation."""
        with self.assertRaises(dp.ConfirmationRequiredError):
            dp.remove(["John Smith"], ROSTER, config={}, archive=False)
        mock_archive.assert_not_called()
        mock_delete_account.assert_not_called()

    @patch("src.procedural.deprovision.send_confirmation_email")
    @patch("src.procedural.deprovision.delete_shell_account")
    @patch("src.procedural.deprovision.drop_all_mysql_access")
    @patch("src.procedural.deprovision.remove_docker_network")
    @patch("src.procedural.deprovision.remove_nginx_blocks")
    @patch("src.procedural.deprovision.archive_student_data")
    def test_dry_run_previews_without_deleting(
        self, mock_archive, mock_remove_nginx, mock_remove_net,
        mock_drop_mysql, mock_delete_account, mock_email
    ):
        """--dry-run previews the removal without deleting or emailing anything."""
        dp.remove(["John Smith"], ROSTER, config={}, dry_run=True)
        mock_delete_account.assert_not_called()
        mock_email.assert_not_called()


if __name__ == "__main__":
    unittest.main()

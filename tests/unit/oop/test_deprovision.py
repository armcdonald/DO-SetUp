"""unittest cases for the StudentLifecycleManager class (promote/remove).

External effects (Unix group changes, account deletion, Docker, nginx,
email) are mocked as private methods on StudentLifecycleManager itself,
since it now owns that business logic directly rather than delegating
to another paradigm's script — see DECISIONS.md. MySQLAccount is still
patchable at the module boundary since it's imported as a class, not a
private method.
"""
import unittest
from unittest.mock import patch

from src.oop.classes import StudentLifecycleManager
from src.oop.classes.student_lifecycle_manager import ConfirmationRequiredError

ROSTER = {
    "yr1-bits": [{"name": "John Smith", "email": "jsmith@student.ca"}],
    "yr1-sac": [{"name": "Jane Doe", "email": "jdoe@student.ca"}],
}


class TestPromote(unittest.TestCase):
    """Tests for StudentLifecycleManager.promote."""

    @patch.object(StudentLifecycleManager, "_set_unix_group")
    def test_yr1_bits_promotes_to_yr2_bits(self, mock_set_group):
        """A yr1-bits student is moved to yr2-bits."""
        manager = StudentLifecycleManager(ROSTER)
        manager.promote(["John Smith"])
        mock_set_group.assert_called_once_with("John Smith", "yr2-bits")

    @patch.object(StudentLifecycleManager, "_set_unix_group")
    def test_yr1_sac_promotes_to_yr2_sac(self, mock_set_group):
        """A yr1-sac student is moved to yr2-sac."""
        manager = StudentLifecycleManager(ROSTER)
        manager.promote(["Jane Doe"])
        mock_set_group.assert_called_once_with("Jane Doe", "yr2-sac")

    @patch.object(StudentLifecycleManager, "_set_unix_group")
    def test_dry_run_reports_without_changing_group(self, mock_set_group):
        """--dry-run reports the intended promotion without applying it."""
        manager = StudentLifecycleManager(ROSTER)
        results = manager.promote(["John Smith"], dry_run=True)
        self.assertEqual(results[0]["to_group"], "yr2-bits")
        mock_set_group.assert_not_called()


class TestRemove(unittest.TestCase):
    """Tests for StudentLifecycleManager.remove."""

    @patch.object(StudentLifecycleManager, "_send_confirmation_email")
    @patch("src.oop.classes.student_lifecycle_manager.MySQLAccount")
    @patch.object(StudentLifecycleManager, "_delete_shell_account")
    @patch.object(StudentLifecycleManager, "_remove_docker_network")
    @patch.object(StudentLifecycleManager, "_remove_nginx_blocks")
    @patch.object(StudentLifecycleManager, "_archive_student_data")
    def test_archives_before_deleting_by_default(
        self, mock_archive, mock_remove_nginx, mock_remove_net,
        mock_delete_account, mock_mysql_account_cls, mock_email
    ):
        """By default, data is archived before the account is deleted."""
        manager = StudentLifecycleManager(ROSTER)
        manager.remove(["John Smith"])
        mock_archive.assert_called_once()
        mock_delete_account.assert_called_once()
        mock_mysql_account_cls.return_value.teardown.assert_called_once()
        mock_email.assert_called_once()

    def test_no_archive_requires_explicit_confirmation(self):
        """Removing with archive=False refuses to proceed without confirmation."""
        manager = StudentLifecycleManager(ROSTER)
        with self.assertRaises(ConfirmationRequiredError):
            manager.remove(["John Smith"], archive=False)

    @patch.object(StudentLifecycleManager, "_send_confirmation_email")
    @patch.object(StudentLifecycleManager, "_delete_shell_account")
    def test_dry_run_previews_without_deleting(self, mock_delete_account, mock_email):
        """--dry-run previews the removal without deleting or emailing anything."""
        manager = StudentLifecycleManager(ROSTER)
        manager.remove(["John Smith"], dry_run=True)
        mock_delete_account.assert_not_called()
        mock_email.assert_not_called()


if __name__ == "__main__":
    unittest.main()

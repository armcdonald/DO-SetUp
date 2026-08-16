"""unittest cases for src/procedural/provision_teachers.py.

External effects (sudo account creation, MySQL, SMTP) are mocked so these
tests exercise the script's decision logic, not the real system.
"""
import os
import unittest
from unittest.mock import patch

from src.procedural import provision_teachers as pt

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
TEACHER_ROSTER = os.path.join(DATA_DIR, "teacher_roster.yaml")

ALL_UNIX_GROUPS = {"yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac"}


class TestLoadTeacherRoster(unittest.TestCase):
    """Tests for provision_teachers.load_teacher_roster."""

    def test_loads_flat_list_no_group_key_required(self):
        """The teacher roster loads without needing any Unix group key."""
        teachers = pt.load_teacher_roster(TEACHER_ROSTER)
        names = {t["name"] for t in teachers}
        self.assertIn("Pat Reynolds", names)
        self.assertIn("Morgan Lee", names)


class TestProvisionTeacher(unittest.TestCase):
    """Tests for provision_teachers.provision_teacher."""

    @patch("src.procedural.provision_teachers.send_credentials_email")
    @patch("src.procedural.provision_teachers.grant_full_mysql_privileges")
    @patch("src.procedural.provision_teachers.create_sudo_shell_account")
    def test_teacher_gets_sudo_and_all_four_unix_groups(
        self, mock_sudo_account, mock_mysql_grant, mock_email
    ):
        """A provisioned teacher is marked sudo and placed in all four groups."""
        entry = {"name": "Pat Reynolds", "email": "preynolds@itas.ca"}
        result = pt.provision_teacher(entry, config={})
        self.assertTrue(result["sudo"])
        self.assertEqual(set(result["unix_groups"]), ALL_UNIX_GROUPS)
        mock_sudo_account.assert_called_once()
        mock_mysql_grant.assert_called_once()
        mock_email.assert_called_once()

    @patch("src.procedural.provision_teachers.send_credentials_email")
    @patch("src.procedural.provision_teachers.grant_full_mysql_privileges")
    @patch("src.procedural.provision_teachers.create_sudo_shell_account")
    def test_dry_run_performs_no_side_effects(
        self, mock_sudo_account, mock_mysql_grant, mock_email
    ):
        """--dry-run computes a plan but never touches the real system."""
        entry = {"name": "Morgan Lee", "email": "mlee@itas.ca"}
        pt.provision_teacher(entry, config={}, dry_run=True)
        mock_sudo_account.assert_not_called()
        mock_mysql_grant.assert_not_called()
        mock_email.assert_not_called()

    @patch("src.procedural.provision_teachers.send_credentials_email")
    @patch("src.procedural.provision_teachers.grant_full_mysql_privileges")
    @patch("src.procedural.provision_teachers.create_sudo_shell_account")
    def test_same_ssh_key_validation_as_students(self, *_mocks):
        """A private key mistakenly submitted is rejected, same as for students."""
        entry = {
            "name": "Pat Reynolds",
            "email": "preynolds@itas.ca",
            "ssh_public_key": "-----BEGIN OPENSSH PRIVATE KEY-----\nbogus",
        }
        with self.assertRaises(ValueError):
            pt.provision_teacher(entry, config={})


if __name__ == "__main__":
    unittest.main()

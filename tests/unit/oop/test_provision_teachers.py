"""unittest cases for the Teacher and TeacherProvisioner classes.

External effects (sudo account creation, MySQL, SMTP) are mocked as
private methods on the Teacher class itself, since Teacher now owns
that business logic directly rather than delegating to another
paradigm's script — see DECISIONS.md.
"""
import os
import unittest
from unittest.mock import patch

from src.oop.classes import Teacher, TeacherProvisioner

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
TEACHER_ROSTER = os.path.join(DATA_DIR, "teacher_roster.yaml")

ALL_UNIX_GROUPS = {"yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac"}


class TestTeacher(unittest.TestCase):
    """Tests for the Teacher class."""

    def test_invalid_ssh_key_rejected_at_construction(self):
        """A private key submitted for a teacher is rejected immediately, at construction time."""
        with self.assertRaises(ValueError):
            Teacher(
                "Pat Reynolds", "preynolds@itas.ca", config={},
                ssh_public_key="-----BEGIN OPENSSH PRIVATE KEY-----\nbogus",
            )

    def test_username_is_derived_from_name(self):
        """A teacher's username is derived the same way as a student's."""
        teacher = Teacher("Pat Reynolds", "preynolds@itas.ca", config={})
        self.assertEqual(teacher.username, "preynolds")

    @patch.object(Teacher, "_send_credentials_email")
    @patch.object(Teacher, "_grant_full_mysql_privileges")
    @patch.object(Teacher, "_create_sudo_shell_account")
    def test_provision_grants_sudo_and_all_unix_groups(
        self, mock_sudo_account, mock_mysql_grant, mock_email
    ):
        """A provisioned teacher is marked sudo and placed in all four Unix groups."""
        teacher = Teacher("Pat Reynolds", "preynolds@itas.ca", config={})
        result = teacher.provision()
        self.assertTrue(result["sudo"])
        self.assertEqual(set(result["unix_groups"]), ALL_UNIX_GROUPS)
        mock_sudo_account.assert_called_once()
        mock_mysql_grant.assert_called_once()
        mock_email.assert_called_once()
        self.assertTrue(teacher.is_provisioned)

    @patch.object(Teacher, "_send_credentials_email")
    @patch.object(Teacher, "_grant_full_mysql_privileges")
    @patch.object(Teacher, "_create_sudo_shell_account")
    def test_dry_run_performs_no_side_effects(
        self, mock_sudo_account, mock_mysql_grant, mock_email
    ):
        """--dry-run computes a plan but never touches the real system."""
        teacher = Teacher("Morgan Lee", "mlee@itas.ca", config={})
        teacher.provision(dry_run=True)
        mock_sudo_account.assert_not_called()
        mock_mysql_grant.assert_not_called()
        mock_email.assert_not_called()
        self.assertFalse(teacher.is_provisioned)


class TestTeacherProvisioner(unittest.TestCase):
    """Tests for the TeacherProvisioner orchestrator class."""

    @patch.object(Teacher, "_send_credentials_email")
    @patch.object(Teacher, "_grant_full_mysql_privileges")
    @patch.object(Teacher, "_create_sudo_shell_account")
    def test_provisions_every_teacher_in_roster(self, *_mocks):
        """Every teacher in the roster file gets provisioned in one pass."""
        provisioner = TeacherProvisioner(config={})
        results = provisioner.provision_from_roster(TEACHER_ROSTER)
        names = {r["name"] for r in results}
        self.assertIn("Pat Reynolds", names)
        self.assertIn("Morgan Lee", names)
        self.assertEqual(len(provisioner.teachers), len(results))


if __name__ == "__main__":
    unittest.main()

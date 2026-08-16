"""unittest cases for the Student and StudentProvisioner classes.

External effects (shell account creation, Docker socket scoping, MySQL,
SMTP) are mocked as private methods on the Student class itself, since
Student now owns that business logic directly rather than delegating to
another paradigm's script — see DECISIONS.md.
"""
import os
import unittest
from unittest.mock import patch

from src.oop.classes import Student, StudentProvisioner, UsernameGenerator

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")


class TestStudent(unittest.TestCase):
    """Tests for the Student class."""

    def test_assign_username_uses_generator(self):
        """assign_username() delegates to the given UsernameGenerator."""
        student = Student("John Smith", "jsmith@student.ca", "yr1-bits", config={})
        generator = UsernameGenerator()
        self.assertEqual(student.assign_username(generator), "jsmith")
        self.assertEqual(student.username, "jsmith")

    def test_provision_before_username_assigned_raises(self):
        """Calling provision() before assign_username() raises, rather than guessing a name."""
        student = Student("John Smith", "jsmith@student.ca", "yr1-bits", config={})
        with self.assertRaises(ValueError):
            student.provision()

    @patch.object(Student, "_send_credentials_email")
    @patch.object(Student, "_create_mysql_user_and_db")
    @patch.object(Student, "_configure_docker_socket_proxy")
    @patch.object(Student, "_create_shell_account")
    def test_provision_touches_every_subsystem_once(
        self, mock_shell, mock_docker_proxy, mock_mysql, mock_email
    ):
        """A real (non-dry-run) provision() call touches every subsystem exactly once."""
        student = Student("John Smith", "jsmith@student.ca", "yr1-bits", config={})
        student.assign_username(UsernameGenerator())
        result = student.provision()
        self.assertEqual(result["username"], "jsmith")
        mock_shell.assert_called_once()
        mock_docker_proxy.assert_called_once()
        mock_mysql.assert_called_once()
        mock_email.assert_called_once()
        self.assertTrue(student.is_provisioned)

    @patch.object(Student, "_send_credentials_email")
    @patch.object(Student, "_create_mysql_user_and_db")
    @patch.object(Student, "_configure_docker_socket_proxy")
    @patch.object(Student, "_create_shell_account")
    def test_dry_run_performs_no_side_effects(
        self, mock_shell, mock_docker_proxy, mock_mysql, mock_email
    ):
        """--dry-run computes a plan but never touches the real system."""
        student = Student("Jane Doe", "jdoe@student.ca", "yr1-sac", config={})
        student.assign_username(UsernameGenerator())
        student.provision(dry_run=True)
        mock_shell.assert_not_called()
        mock_docker_proxy.assert_not_called()
        mock_mysql.assert_not_called()
        mock_email.assert_not_called()
        self.assertFalse(student.is_provisioned)


class TestStudentProvisioner(unittest.TestCase):
    """Tests for the StudentProvisioner orchestrator class."""

    @patch.object(Student, "_send_credentials_email")
    @patch.object(Student, "_create_mysql_user_and_db")
    @patch.object(Student, "_configure_docker_socket_proxy")
    @patch.object(Student, "_create_shell_account")
    def test_collision_within_roster_gets_suffixed_username(self, *_mocks):
        """Two students who'd share a base username get disambiguated in roster order."""
        provisioner = StudentProvisioner(config={})
        results = provisioner.provision_from_roster(ROSTER)
        usernames = [r["username"] for r in results if r["name"] in ("John Smith", "Jane Smith")]
        self.assertIn("jsmith", usernames)
        self.assertIn("jsmith2", usernames)

    @patch.object(Student, "_send_credentials_email")
    @patch.object(Student, "_create_mysql_user_and_db")
    @patch.object(Student, "_configure_docker_socket_proxy")
    @patch.object(Student, "_create_shell_account")
    def test_students_property_reflects_last_run(self, *_mocks):
        """The students property exposes the Student objects built by the last run."""
        provisioner = StudentProvisioner(config={})
        provisioner.provision_from_roster(ROSTER)
        self.assertTrue(all(isinstance(s, Student) for s in provisioner.students))
        self.assertTrue(len(provisioner.students) > 0)


if __name__ == "__main__":
    unittest.main()

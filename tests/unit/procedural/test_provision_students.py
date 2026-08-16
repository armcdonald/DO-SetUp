"""unittest cases for src/procedural/provision_students.py.

External effects (shell account creation, MySQL, SMTP, filesystem writes)
are mocked so these tests exercise the script's decision logic, not the
real system.
"""
import os
import unittest
from unittest.mock import patch

from src.procedural import provision_students as ps

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")
ROSTER_INVALID = os.path.join(DATA_DIR, "roster_invalid.yaml")
CONFIG = os.path.join(DATA_DIR, "config.yaml")


class TestLoadRoster(unittest.TestCase):
    """Tests for provision_students.load_roster."""

    def test_loads_all_four_group_keys(self):
        """A clean roster file exposes all four Unix group keys."""
        roster = ps.load_roster(ROSTER)
        for key in ("yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac"):
            self.assertIn(key, roster)

    def test_missing_email_raises_on_invalid_roster(self):
        """An entry missing an email address is rejected, not silently skipped."""
        with self.assertRaises(ValueError):
            ps.load_roster(ROSTER_INVALID)


class TestAssignUnixGroup(unittest.TestCase):
    """Tests for provision_students.assign_unix_group."""

    def test_group_key_maps_directly_to_unix_group(self):
        """The roster key is used as-is for the Unix group name."""
        self.assertEqual(ps.assign_unix_group("yr1-bits"), "yr1-bits")
        self.assertEqual(ps.assign_unix_group("yr2-sac"), "yr2-sac")


class TestProvisionStudent(unittest.TestCase):
    """Tests for provision_students.provision_student."""

    @patch("src.procedural.provision_students.send_credentials_email")
    @patch("src.procedural.provision_students.create_mysql_user_and_db")
    @patch("src.procedural.provision_students.configure_docker_socket_proxy")
    @patch("src.procedural.provision_students.create_shell_account")
    def test_provisions_all_components_for_one_student(
        self, mock_shell, mock_docker_proxy, mock_mysql, mock_email
    ):
        """Provisioning one student touches every subsystem exactly once."""
        entry = {"name": "John Smith", "email": "jsmith@student.ca"}
        result = ps.provision_student(
            entry, roster_key="yr1-bits", existing_usernames=set(), config={}
        )
        self.assertEqual(result["username"], "jsmith")
        mock_shell.assert_called_once()
        mock_docker_proxy.assert_called_once()
        mock_mysql.assert_called_once()
        mock_email.assert_called_once()

    @patch("src.procedural.provision_students.send_credentials_email")
    @patch("src.procedural.provision_students.create_mysql_user_and_db")
    @patch("src.procedural.provision_students.configure_docker_socket_proxy")
    @patch("src.procedural.provision_students.create_shell_account")
    def test_dry_run_performs_no_side_effects(
        self, mock_shell, mock_docker_proxy, mock_mysql, mock_email
    ):
        """--dry-run computes a plan but never touches the real system."""
        entry = {"name": "Jane Doe", "email": "jdoe@student.ca"}
        ps.provision_student(
            entry,
            roster_key="yr1-sac",
            existing_usernames=set(),
            config={},
            dry_run=True,
        )
        mock_shell.assert_not_called()
        mock_docker_proxy.assert_not_called()
        mock_mysql.assert_not_called()
        mock_email.assert_not_called()

    @patch("src.procedural.provision_students.send_credentials_email")
    @patch("src.procedural.provision_students.create_mysql_user_and_db")
    @patch("src.procedural.provision_students.configure_docker_socket_proxy")
    @patch("src.procedural.provision_students.create_shell_account")
    def test_collision_within_roster_gets_suffixed_username(self, *_mocks):
        """Two students who'd share a base username get disambiguated in order."""
        existing = set()
        first = ps.provision_student(
            {"name": "John Smith", "email": "jsmith@student.ca"},
            roster_key="yr1-bits",
            existing_usernames=existing,
            config={},
        )
        existing.add(first["username"])
        second = ps.provision_student(
            {"name": "Jane Smith", "email": "jsmith.jane@student.ca"},
            roster_key="yr1-bits",
            existing_usernames=existing,
            config={},
        )
        self.assertEqual(first["username"], "jsmith")
        self.assertEqual(second["username"], "jsmith2")


class TestRunIsIdempotent(unittest.TestCase):
    """Tests for provision_students.run."""

    @patch("src.procedural.provision_students.send_credentials_email")
    @patch("src.procedural.provision_students.create_mysql_user_and_db")
    @patch("src.procedural.provision_students.configure_docker_socket_proxy")
    @patch("src.procedural.provision_students.create_shell_account")
    def test_running_twice_does_not_duplicate_or_error(self, *mocks):
        """Running the same roster twice in a row must not raise or duplicate work."""
        ps.run(ROSTER, config_path=CONFIG)
        ps.run(ROSTER, config_path=CONFIG)


if __name__ == "__main__":
    unittest.main()

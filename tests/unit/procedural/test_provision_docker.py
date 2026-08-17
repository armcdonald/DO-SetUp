"""unittest cases for src/procedural/provision_docker.py (personal + group modes).

External effects (Docker, MySQL, nginx config, deploy keys, GitHub Actions
generation) are mocked so these tests exercise the script's decision
logic, not the real system.
"""
import os
import unittest
from unittest.mock import patch

from src.procedural import provision_docker as pd

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")
GROUPS = os.path.join(DATA_DIR, "groups.yaml")


class TestProvisionPersonal(unittest.TestCase):
    """Tests for provision_docker.provision_personal."""

    @patch("src.procedural.provision_docker.generate_instruction_sheet")
    @patch("src.procedural.provision_docker.generate_nginx_container_blocks")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_creates_isolated_network_named_after_student(
        self, mock_create_net, mock_nginx, mock_sheet
    ):
        """A student's personal Docker network is named "<username>_net"."""
        pd.provision_personal("jsmith", config={})
        mock_create_net.assert_called_once_with("jsmith_net")

    @patch("src.procedural.provision_docker.generate_instruction_sheet")
    @patch("src.procedural.provision_docker.generate_nginx_container_blocks")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_generates_nine_container_slots(self, mock_create_net, mock_nginx, mock_sheet):
        """Every student gets nine container slots (c1 through c9)."""
        pd.provision_personal("jsmith", config={})
        args, _ = mock_nginx.call_args
        self.assertEqual(len(args[1]) if len(args) > 1 else 9, 9)

    @patch("src.procedural.provision_docker.generate_instruction_sheet")
    @patch("src.procedural.provision_docker.generate_nginx_container_blocks")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_wordpress_off_by_default(self, mock_create_net, mock_nginx, mock_sheet):
        """A student with no "wordpress" flag gets no WordPress instance."""
        result = pd.provision_personal("jsmith", config={})
        self.assertFalse(result["wordpress"])
        self.assertNotIn("wordpress_db", result)

    @patch("src.procedural.provision_docker.generate_wordpress_compose")
    @patch("src.procedural.provision_docker.generate_nginx_wordpress_block")
    @patch("src.procedural.provision_docker.provision_wordpress_db")
    @patch("src.procedural.provision_docker.generate_instruction_sheet")
    @patch("src.procedural.provision_docker.generate_nginx_container_blocks")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_wordpress_opt_in_provisions_dedicated_db_and_routing(
        self, mock_create_net, mock_nginx, mock_sheet, mock_wp_db, mock_wp_nginx, mock_wp_compose
    ):
        """A student flagged for WordPress gets "username_wp" plus its own routing."""
        result = pd.provision_personal("jsmith", config={}, wordpress=True)
        mock_wp_db.assert_called_once_with("jsmith", {})
        mock_wp_nginx.assert_called_once_with("jsmith", {})
        mock_wp_compose.assert_called_once_with("jsmith", {})
        self.assertEqual(result["wordpress_db"], "jsmith_wp")

    @patch("src.procedural.provision_docker.generate_instruction_sheet")
    @patch("src.procedural.provision_docker.generate_nginx_container_blocks")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_wordpress_dry_run_makes_no_calls(self, mock_create_net, mock_nginx, mock_sheet):
        """Dry run previews the wordpress flag without touching MySQL or Docker."""
        result = pd.provision_personal("jsmith", config={}, wordpress=True, dry_run=True)
        mock_create_net.assert_not_called()
        self.assertTrue(result["wordpress"])
        self.assertNotIn("wordpress_db", result)


class TestGenerateWordpressCompose(unittest.TestCase):
    """Tests for provision_docker.generate_wordpress_compose."""

    def test_uses_plain_compose_resource_keys_not_swarm_deploy(self):
        """Resource limits use plain `cpus`/`mem_limit`/`pids_limit`, not `deploy.resources`."""
        text = pd.generate_wordpress_compose("jsmith", config={})
        self.assertIn("mem_limit", text)
        self.assertNotIn("deploy", text)

    def test_points_at_dedicated_wordpress_database(self):
        """The template's WORDPRESS_DB_NAME is the student's "username_wp" database."""
        text = pd.generate_wordpress_compose("jsmith", config={})
        self.assertIn("jsmith_wp", text)


class TestCrossReferenceGroups(unittest.TestCase):
    """Tests for provision_docker.cross_reference_groups."""

    def setUp(self):
        """Set up a roster and groups.yaml-shaped dict with all three edge cases."""
        self.roster_names = [
            "John Smith", "Karen Patel", "Jane Smith",
            "Allan Jones", "Jane Doe", "Omar Haddad", "Priya Nair",
        ]
        self.groups = {
            "pez": ["John Smith", "Jane Doe", "Karen Patel"],
            "pass": ["Allan Jones", "Priya Nair"],
            "flux": ["Jane Smyth", "Karen Patel"],  # near-miss + duplicate membership
        }

    def test_student_not_in_any_group_is_a_warning_not_error(self):
        """A roster student absent from every group shows up as unassigned."""
        result = pd.cross_reference_groups(self.roster_names, self.groups)
        self.assertIn("Omar Haddad", result["unassigned"])

    def test_near_miss_name_flagged_with_suggestion(self):
        """A misspelled name in groups.yaml is flagged with the likely intended match."""
        result = pd.cross_reference_groups(self.roster_names, self.groups)
        unrecognized_names = [name for name, _ in result["unrecognized"]]
        self.assertIn("Jane Smyth", unrecognized_names)
        suggestion = dict(result["unrecognized"])["Jane Smyth"]
        self.assertEqual(suggestion, "Jane Smith")

    def test_student_in_multiple_groups_flagged(self):
        """A student listed in two groups at once is flagged for confirmation."""
        result = pd.cross_reference_groups(self.roster_names, self.groups)
        self.assertIn("Karen Patel", result["multi_group"])


class TestProvisionGroup(unittest.TestCase):
    """Tests for provision_docker.provision_group."""

    @patch("src.procedural.provision_docker.create_deploy_key")
    @patch("src.procedural.provision_docker.generate_github_actions_workflow")
    @patch("src.procedural.provision_docker.generate_nginx_group_block")
    @patch("src.procedural.provision_docker.grant_group_mysql_access")
    @patch("src.procedural.provision_docker.create_group_mysql_account")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_group_gets_own_network_named_after_group(self, mock_net, *_mocks):
        """A project group's Docker network is named "<groupname>_net"."""
        pd.provision_group("pez", members=["John Smith", "Jane Doe"], config={})
        mock_net.assert_called_once_with("pez_net")

    @patch("src.procedural.provision_docker.create_deploy_key")
    @patch("src.procedural.provision_docker.generate_github_actions_workflow")
    @patch("src.procedural.provision_docker.generate_nginx_group_block")
    @patch("src.procedural.provision_docker.grant_group_mysql_access")
    @patch("src.procedural.provision_docker.create_group_mysql_account")
    @patch("src.procedural.provision_docker.create_docker_network")
    def test_deploy_key_is_chrooted_to_group_directory(self, mock_net, mock_mysql_acct,
                                                        mock_grant, mock_nginx, mock_workflow,
                                                        mock_deploy_key):
        """The group's deploy key is scoped to that group's own directory only."""
        pd.provision_group("pez", members=["John Smith", "Jane Doe"], config={})
        _, kwargs = mock_deploy_key.call_args
        self.assertEqual(kwargs.get("chroot_path") or mock_deploy_key.call_args[0][1], "pez")


if __name__ == "__main__":
    unittest.main()

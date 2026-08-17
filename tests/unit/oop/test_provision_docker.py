"""unittest cases for DockerNetwork, Group, and DockerProvisioner.

External effects (Docker, MySQL, nginx config, deploy keys, GitHub
Actions generation) are mocked either at `src.core.docker_engine` (the
one shared connection layer DockerNetwork wraps directly) or as private
methods on the class that owns them (Group, NginxConfig), since each
class now owns its provisioning business logic directly rather than
delegating to another paradigm's script — see DECISIONS.md.
"""
import os
import unittest
from unittest.mock import patch

from src.oop.classes import DockerNetwork, DockerProvisioner, Group, MySQLAccount
from src.oop.classes.nginx_config import NginxConfig

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")
GROUPS = os.path.join(DATA_DIR, "groups.yaml")


class TestDockerNetwork(unittest.TestCase):
    """Tests for the DockerNetwork class."""

    @patch("src.oop.classes.docker_network.create_network")
    def test_create_uses_owner_based_naming(self, mock_create):
        """A network's name is always "<owner>_net", regardless of owner type."""
        network = DockerNetwork("jsmith")
        network.create()
        mock_create.assert_called_once_with("jsmith_net")
        self.assertTrue(network.is_created)

    @patch("src.oop.classes.docker_network.remove_network")
    def test_remove_marks_network_as_not_created(self, mock_remove):
        """After remove(), is_created reflects that the network is gone."""
        network = DockerNetwork("jsmith")
        network._created = True
        network.remove()
        self.assertFalse(network.is_created)


class TestGroup(unittest.TestCase):
    """Tests for the Group class."""

    @patch.object(Group, "_create_deploy_key")
    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "_create_mysql_account")
    def test_provision_creates_own_network_named_after_group(
        self, mock_mysql_acct, mock_grant, mock_deploy_key
    ):
        """A group's network is created and named "<groupname>_net"."""
        group = Group("pez", ["John Smith", "Jane Doe"], config={})
        with patch.object(group.network, "create") as mock_create:
            group.provision()
            mock_create.assert_called_once()
        self.assertEqual(group.network.name, "pez_net")

    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "_create_mysql_account")
    def test_deploy_key_is_chrooted_to_group_directory(self, mock_mysql_acct, mock_grant):
        """The group's deploy key is scoped to that group's own directory."""
        group = Group("pez", ["John Smith", "Jane Doe"], config={})
        with patch.object(group.network, "create"), patch.object(
            Group, "_create_deploy_key", return_value={"public_key": "x", "chroot_path": "pez"}
        ) as mock_deploy_key:
            group.provision()
        mock_deploy_key.assert_called_once()
        self.assertEqual(group._deploy_key["chroot_path"], "pez")

    @patch.object(Group, "_create_deploy_key")
    @patch.object(Group, "_create_mysql_account")
    def test_every_member_is_granted_mysql_access(self, mock_mysql_acct, mock_deploy_key):
        """provision() grants MySQL access to every listed member."""
        group = Group("pez", ["John Smith", "Jane Doe"], config={})
        with patch.object(group.network, "create"), patch.object(
            Group, "grant_member_access"
        ) as mock_grant:
            group.provision()
        self.assertEqual(mock_grant.call_count, 2)


class TestDockerProvisioner(unittest.TestCase):
    """Tests for the DockerProvisioner orchestrator class."""

    def test_cross_reference_flags_unassigned_unrecognized_and_multi_group(self):
        """cross_reference() surfaces all three edge cases from groups.yaml."""
        provisioner = DockerProvisioner(config={})
        result = provisioner.cross_reference(ROSTER, GROUPS)
        self.assertIn("Omar Haddad", result["unassigned"])
        self.assertIn("Karen Patel", result["multi_group"])
        unrecognized_names = [name for name, _ in result["unrecognized"]]
        self.assertIn("Jane Smyth", unrecognized_names)

    @patch("src.oop.classes.docker_network.create_network")
    @patch.object(NginxConfig, "render_wordpress_compose")
    @patch.object(NginxConfig, "render_wordpress_block")
    @patch.object(MySQLAccount, "provision_wordpress")
    @patch.object(NginxConfig, "render_instruction_sheet")
    @patch.object(NginxConfig, "render_personal_blocks")
    def test_provision_personal_creates_one_network_per_student(
        self, mock_nginx_blocks, mock_sheet, mock_wp_db, mock_wp_block, mock_wp_compose,
        mock_create_net,
    ):
        """Personal mode creates one Docker network per student in the roster."""
        provisioner = DockerProvisioner(config={})
        results = provisioner.provision_personal(ROSTER)
        self.assertEqual(mock_create_net.call_count, len(results))

    @patch("src.oop.classes.docker_network.create_network")
    @patch.object(NginxConfig, "render_wordpress_compose")
    @patch.object(NginxConfig, "render_wordpress_block")
    @patch.object(MySQLAccount, "provision_wordpress")
    @patch.object(NginxConfig, "render_instruction_sheet")
    @patch.object(NginxConfig, "render_personal_blocks")
    def test_provision_personal_provisions_wordpress_for_flagged_students_only(
        self, mock_nginx_blocks, mock_sheet, mock_wp_db, mock_wp_block, mock_wp_compose,
        mock_create_net,
    ):
        """Only roster entries flagged "wordpress: true" get a WordPress instance."""
        provisioner = DockerProvisioner(config={})
        results = provisioner.provision_personal(ROSTER)
        wp_results = [r for r in results if r["wordpress"]]
        self.assertEqual(len(wp_results), 1)
        self.assertEqual(wp_results[0]["username"], "kpatel")
        self.assertEqual(wp_results[0]["wordpress_db"], "kpatel_wp")
        mock_wp_db.assert_called_once()
        mock_wp_block.assert_called_once()
        mock_wp_compose.assert_called_once()

    @patch.object(Group, "_create_deploy_key")
    @patch.object(Group, "grant_member_access")
    @patch.object(Group, "_create_mysql_account")
    @patch("src.oop.classes.docker_network.create_network")
    def test_provision_groups_builds_one_group_object_per_entry(
        self, mock_create_net, mock_mysql_acct, mock_grant, mock_deploy_key
    ):
        """provision_groups() builds one Group instance per entry in groups.yaml."""
        provisioner = DockerProvisioner(config={})
        output = provisioner.provision_groups(GROUPS, roster_path=ROSTER)
        self.assertEqual(len(provisioner.groups), len(output["results"]))
        self.assertTrue(all(isinstance(g, Group) for g in provisioner.groups))


if __name__ == "__main__":
    unittest.main()

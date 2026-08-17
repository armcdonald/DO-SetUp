"""unittest cases for the MySQLAccount and MySQLProvisioner classes.

External MySQL effects are mocked as private methods on MySQLAccount
itself, since MySQLAccount now owns every grant/revoke/clone statement
directly (built on its own `MySQLConnection`) rather than delegating to
another paradigm's script — see DECISIONS.md. `generate_password`
remains patchable at the module boundary since it's still a plain
imported function, not a method.
"""
import unittest
from unittest.mock import patch

from src.oop.classes import MySQLAccount, MySQLProvisioner


class TestMySQLAccount(unittest.TestCase):
    """Tests for the MySQLAccount class."""

    @patch.object(MySQLAccount, "_grant_wildcard_privileges")
    @patch.object(MySQLAccount, "_create_database")
    @patch.object(MySQLAccount, "_create_user")
    @patch("src.oop.classes.mysql_account.generate_password")
    def test_provision_personal_creates_db_and_wildcard_grant(
        self, mock_gen_pw, mock_create_user, mock_create_db, mock_grant
    ):
        """provision_personal() creates "username_db" and a wildcard grant, and caches the password."""
        mock_gen_pw.return_value = "s3cret"
        account = MySQLAccount("jsmith")
        result = account.provision_personal()
        mock_create_db.assert_called_once_with("jsmith_db")
        mock_grant.assert_called_once_with("jsmith_%")
        self.assertEqual(result["password"], "s3cret")
        self.assertEqual(account.password, "s3cret")

    @patch.object(MySQLAccount, "_create_database")
    def test_provision_wordpress_creates_dedicated_db_only(self, mock_create_db):
        """provision_wordpress() creates "username_wp" — no user or grant call."""
        account = MySQLAccount("jsmith")
        result = account.provision_wordpress()
        mock_create_db.assert_called_once_with("jsmith_wp")
        self.assertEqual(result["db_name"], "jsmith_wp")

    @patch.object(MySQLAccount, "_grant_select_only")
    @patch.object(MySQLAccount, "_create_database")
    def test_provision_shared_grants_select_only(self, mock_create_db, mock_grant):
        """provision_shared() grants SELECT-only access to the specified group."""
        account = MySQLAccount("readonly_catalog")
        account.provision_shared("readonly_catalog", grant_to="yr1-bits")
        mock_grant.assert_called_once_with("readonly_catalog", "yr1-bits")

    @patch.object(MySQLAccount, "_grant_full_privileges_on_own_copy")
    @patch.object(MySQLAccount, "_clone_database")
    def test_provision_seeded_clones_template_into_own_copy(self, mock_clone, mock_grant):
        """provision_seeded() clones the template into "username_templatename"."""
        account = MySQLAccount("jsmith")
        result = account.provision_seeded("midterm_template")
        mock_clone.assert_called_once_with("midterm_template", "jsmith_midterm_template")
        mock_grant.assert_called_once_with("jsmith_midterm_template")
        self.assertEqual(result["db_name"], "jsmith_midterm_template")

    @patch.object(MySQLAccount, "_drop_user")
    @patch.object(MySQLAccount, "_drop_seeded_databases")
    @patch.object(MySQLAccount, "_revoke_all_grants")
    def test_teardown_revokes_drops_and_removes_user(
        self, mock_revoke, mock_drop_seeded, mock_drop_user
    ):
        """teardown() revokes grants, drops seeded copies, then removes the user."""
        account = MySQLAccount("jsmith")
        result = account.teardown()
        mock_revoke.assert_called_once()
        mock_drop_seeded.assert_called_once()
        mock_drop_user.assert_called_once()
        self.assertTrue(result["removed"])


class TestMySQLProvisioner(unittest.TestCase):
    """Tests for the MySQLProvisioner orchestrator class."""

    @patch.object(MySQLAccount, "_grant_wildcard_privileges")
    @patch.object(MySQLAccount, "_create_database")
    @patch.object(MySQLAccount, "_create_user")
    def test_provisioner_reuses_the_same_account_instance(
        self, mock_create_user, mock_create_db, mock_grant
    ):
        """Calling the provisioner twice for the same username reuses one MySQLAccount."""
        provisioner = MySQLProvisioner(config={})
        provisioner.provision_personal("jsmith")
        first_account = provisioner._get_account("jsmith")
        provisioner.provision_personal("jsmith")
        second_account = provisioner._get_account("jsmith")
        self.assertIs(first_account, second_account)


if __name__ == "__main__":
    unittest.main()

"""unittest cases for src/procedural/provision_mysql.py (personal/shared/seeded modes).

External MySQL effects are mocked so these tests exercise the script's
decision logic, not a real database.
"""
import unittest
from unittest.mock import patch

from src.procedural import provision_mysql as pm


class TestProvisionPersonalDb(unittest.TestCase):
    """Tests for provision_mysql.provision_personal_db."""

    @patch("src.procedural.provision_mysql.grant_wildcard_privileges")
    @patch("src.procedural.provision_mysql.create_mysql_database")
    @patch("src.procedural.provision_mysql.create_mysql_user")
    @patch("src.procedural.provision_mysql.generate_password")
    def test_default_db_and_wildcard_grant_created(
        self, mock_gen_pw, mock_create_user, mock_create_db, mock_grant
    ):
        """Personal mode creates "username_db" and a wildcard grant on "username_%"."""
        mock_gen_pw.return_value = "s3cret"
        result = pm.provision_personal_db("jsmith", config={})
        mock_create_db.assert_called_with("jsmith_db")
        mock_grant.assert_called_with("jsmith", "jsmith_%")
        self.assertEqual(result["password"], "s3cret")


class TestProvisionWordpressDb(unittest.TestCase):
    """Tests for provision_mysql.provision_wordpress_db."""

    @patch("src.procedural.provision_mysql.create_mysql_database")
    def test_creates_username_wp_database_only(self, mock_create_db):
        """WordPress gets "username_wp" — no separate MySQL user or grant."""
        result = pm.provision_wordpress_db("jsmith", config={})
        mock_create_db.assert_called_once_with("jsmith_wp", {})
        self.assertEqual(result["db_name"], "jsmith_wp")

    @patch("src.procedural.provision_mysql.create_mysql_database")
    def test_dry_run_skips_database_creation(self, mock_create_db):
        """Dry run previews the database name without creating anything."""
        result = pm.provision_wordpress_db("jsmith", config={}, dry_run=True)
        mock_create_db.assert_not_called()
        self.assertEqual(result["db_name"], "jsmith_wp")
        self.assertTrue(result["dry_run"])


class TestProvisionSharedDb(unittest.TestCase):
    """Tests for provision_mysql.provision_shared_db."""

    @patch("src.procedural.provision_mysql.grant_select_only")
    @patch("src.procedural.provision_mysql.create_mysql_database")
    def test_shared_db_grants_select_only_to_group(self, mock_create_db, mock_grant):
        """A shared database grants SELECT-only to the named Unix group."""
        pm.provision_shared_db("readonly_catalog", grant_to="yr1-bits", config={})
        mock_grant.assert_called_once_with("readonly_catalog", "yr1-bits")

    @patch("src.procedural.provision_mysql.grant_select_only")
    @patch("src.procedural.provision_mysql.create_mysql_database")
    def test_shared_db_can_grant_to_all_students(self, mock_create_db, mock_grant):
        """A shared database can grant SELECT-only to every student at once."""
        pm.provision_shared_db("readonly_catalog", grant_to="all", config={})
        mock_grant.assert_called_once_with("readonly_catalog", "all")


class TestProvisionSeededDb(unittest.TestCase):
    """Tests for provision_mysql.provision_seeded_db."""

    @patch("src.procedural.provision_mysql.grant_full_privileges_on_own_copy")
    @patch("src.procedural.provision_mysql.clone_database")
    def test_seeded_db_named_after_student_and_template(self, mock_clone, mock_grant):
        """A seeded database is named "username_templatename" and cloned from the template."""
        pm.provision_seeded_db("jsmith", template_dbname="midterm_template", config={})
        mock_clone.assert_called_once_with("midterm_template", "jsmith_midterm_template")
        mock_grant.assert_called_once_with("jsmith", "jsmith_midterm_template")


class TestTeardown(unittest.TestCase):
    """Tests for provision_mysql.teardown."""

    @patch("src.procedural.provision_mysql.drop_mysql_user")
    @patch("src.procedural.provision_mysql.drop_seeded_databases")
    @patch("src.procedural.provision_mysql.revoke_all_grants")
    def test_teardown_revokes_drops_and_removes_user(
        self, mock_revoke, mock_drop_seeded, mock_drop_user
    ):
        """Teardown revokes grants, drops seeded copies, then removes the user."""
        pm.teardown("jsmith", config={})
        mock_revoke.assert_called_once()
        mock_drop_seeded.assert_called_once()
        mock_drop_user.assert_called_once()


if __name__ == "__main__":
    unittest.main()

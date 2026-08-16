"""Defines MySQLProvisioner, the orchestrator around MySQLAccount for CLI use."""
from .mysql_account import MySQLAccount


class MySQLProvisioner:
    """Thin orchestrator that creates and remembers MySQLAccount instances.

    Exists mainly so the CLI entry point has one object to hand argparse's
    parsed options to, consistent with the other *Provisioner classes.
    """

    def __init__(self, config):
        """Initialize the provisioner with a merged config.

        Args:
            config: Merged config dict.
        """
        self._config = config
        self._accounts = {}

    def _get_account(self, username):
        """Get or create the MySQLAccount for a given username.

        Args:
            username: The MySQL username.

        Returns:
            The cached or newly created MySQLAccount.
        """
        if username not in self._accounts:
            self._accounts[username] = MySQLAccount(username, config=self._config)
        return self._accounts[username]

    def provision_personal(self, username):
        """Provision a student's default database and wildcard grant.

        Args:
            username: The student's username.

        Returns:
            Dict describing what was provisioned.
        """
        return self._get_account(username).provision_personal()

    def provision_shared(self, db_name, grant_to):
        """Provision a shared, read-only database.

        Args:
            db_name: The shared database's name.
            grant_to: A Unix group name, or "all" for every student.

        Returns:
            Dict describing what was provisioned.
        """
        return self._get_account(db_name).provision_shared(db_name, grant_to)

    def provision_seeded(self, username, template_dbname):
        """Clone a template database into a student's own writable copy.

        Args:
            username: The student's username.
            template_dbname: The template database to clone.

        Returns:
            Dict describing what was provisioned.
        """
        return self._get_account(username).provision_seeded(template_dbname)

    def teardown(self, username):
        """Tear down a student's or group's MySQL account entirely.

        Args:
            username: The MySQL username to tear down.

        Returns:
            Dict confirming the teardown.
        """
        return self._get_account(username).teardown()

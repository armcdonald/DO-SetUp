"""Defines MySQLAccount, the OOP wrapper around a personal/shared/seeded MySQL account.

Every grant pattern here is this class's own implementation, built on
`MySQLConnection` (in turn built on `src.core.mysql_engine`) rather
than on procedural's `provision_mysql.py` — see DECISIONS.md for why
OOP owns its account-lifecycle business logic independently instead of
delegating to another paradigm's script. The actual grant statements
match procedural's byte-for-byte, since DESIGN.md requires all three
paradigms to produce identical results and differ only in structure.
"""
import os
import re
import subprocess

from src.core.identifiers import assert_safe_identifier
from src.core.secrets_util import generate_password

from .mysql_connection import MySQLConnection

#: Wildcard grant patterns are always "{safe_identifier}_%" in this codebase —
#: never taken verbatim from external input — so this is a narrow, specific
#: allowance rather than a general escape hatch. Kept identical to
#: procedural's pattern since both must reject the same inputs.
_WILDCARD_GRANT_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*_%$")


class MySQLAccount:
    """A MySQL account for one student, project group, or shared resource.

    Covers all three modes described in DESIGN.md ("MySQL"): a personal
    account with a default database and wildcard grant, a shared
    read-only database, or a seeded per-student clone of a template
    database. Each mode is a separate method rather than a separate
    class, since they all operate on the same underlying account. Every
    grant/revoke/clone statement is implemented as a private method on
    this class, using its own `MySQLConnection` — nothing here is
    imported from `src.procedural`.
    """

    def __init__(self, username, config=None):
        """Initialize a MySQL account wrapper for a given username.

        Args:
            username: The MySQL username (student username or group name).
            config: Merged config dict.
        """
        self._username = username
        self._config = config or {}
        self._connection = MySQLConnection(self._config)
        self._password = None

    @property
    def username(self):
        """Return the MySQL username this account represents."""
        return self._username

    @property
    def password(self):
        """Return the generated password, if provision_personal() has run."""
        return self._password

    def _create_user(self, password):
        """Create this account's MySQL user.

        Args:
            password: The account's password.
        """
        self._connection.execute(
            "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
            (self._username, "%", password),
        )

    def _create_database(self, db_name):
        """Create a MySQL database if it doesn't already exist.

        Args:
            db_name: The database name to create.
        """
        identifier = self._connection.quote_identifier(db_name, label="database name")
        self._connection.execute(f"CREATE DATABASE IF NOT EXISTS {identifier};")

    def _grant_wildcard_privileges(self, db_pattern):
        """Grant this account full privileges on every database matching a wildcard pattern.

        Args:
            db_pattern: A pattern of the form "username_%" (the only
                wildcard shape this codebase generates).

        Raises:
            ValueError: If `db_pattern` isn't of the expected shape.
        """
        if not _WILDCARD_GRANT_PATTERN.match(db_pattern):
            raise ValueError(
                f"db_pattern {db_pattern!r} must be a safe identifier followed by '_%'."
            )
        base = db_pattern[:-2]  # strip trailing "_%"
        assert_safe_identifier(base, label="username")
        escaped_pattern = f"{base}\\_%"  # literal underscore, wildcard %
        self._connection.execute(
            f"GRANT ALL PRIVILEGES ON `{escaped_pattern}`.* TO %s@%s;",
            (self._username, "%"),
        )

    def _grant_select_only(self, db_name, grant_to):
        """Grant SELECT-only access to a shared database.

        Args:
            db_name: The shared database's name.
            grant_to: A Unix group name, or "all" for every student.
        """
        identifier = self._connection.quote_identifier(db_name, label="database name")
        if grant_to == "all":
            grantee = "itas_all_students"
        else:
            assert_safe_identifier(grant_to, label="grant target")
            grantee = grant_to
        self._connection.execute(f"GRANT SELECT ON {identifier}.* TO %s@%s;", (grantee, "%"))

    def _clone_database(self, source_db, target_db):
        """Clone a template database into a new copy.

        Shells out to `mysqldump`/`mysql` — there's no pure-Python
        equivalent that reliably reproduces a full schema+data dump; see
        DECISIONS.md. Always list-form argv, validated identifiers, and
        the root password passed via `MYSQL_PWD` rather than a
        command-line flag so it never appears in `ps` output.

        Args:
            source_db: The template database's name.
            target_db: The new database's name.
        """
        assert_safe_identifier(source_db, label="source database name")
        assert_safe_identifier(target_db, label="target database name")

        host = str(self._config.get("mysql_host", "127.0.0.1"))
        port = str(self._config.get("mysql_port", 3306))
        user = self._config.get("mysql_root_user", "root")
        password_env_var = self._config.get("mysql_root_password_env", "MYSQL_ROOT_PASSWORD")
        env = {**os.environ, "MYSQL_PWD": os.environ.get(password_env_var, "")}

        dump = subprocess.run(
            ["mysqldump", "-h", host, "-P", port, "-u", user, source_db],
            check=True, capture_output=True, text=True, env=env,
        )
        self._create_database(target_db)
        subprocess.run(
            ["mysql", "-h", host, "-P", port, "-u", user, target_db],
            input=dump.stdout, text=True, check=True, env=env,
        )

    def _grant_full_privileges_on_own_copy(self, db_name):
        """Grant this account full read/write access to its own cloned database.

        Args:
            db_name: The account's cloned database name.
        """
        identifier = self._connection.quote_identifier(db_name, label="database name")
        self._connection.execute(
            f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (self._username, "%")
        )

    def _drop_user(self):
        """Drop this account's MySQL user."""
        self._connection.execute("DROP USER IF EXISTS %s@%s;", (self._username, "%"))

    def _drop_seeded_databases(self):
        """Drop every seeded database copy belonging to this account."""
        assert_safe_identifier(self._username, label="username")
        rows = self._connection.fetch_all(
            "SHOW DATABASES LIKE %s;", (f"{self._username}\\_%",)
        )
        for (db_name,) in rows:
            identifier = self._connection.quote_identifier(db_name, label="database name")
            self._connection.execute(f"DROP DATABASE IF EXISTS {identifier};")

    def _revoke_all_grants(self):
        """Revoke every grant held by this account, ahead of dropping it."""
        self._connection.execute(
            "REVOKE ALL PRIVILEGES, GRANT OPTION FROM %s@%s;", (self._username, "%")
        )

    def provision_personal(self):
        """Create the default per-user database and wildcard grant.

        Returns:
            Dict with the created database name and generated password.
        """
        self._password = generate_password()
        db_name = f"{self._username}_db"
        self._create_user(self._password)
        self._create_database(db_name)
        self._grant_wildcard_privileges(f"{self._username}_%")
        return {"username": self._username, "db_name": db_name, "password": self._password}

    def provision_wordpress(self):
        """Create the dedicated database for this account's opt-in WordPress instance.

        Only creates "username_wp" — no separate MySQL user or grant, since
        this account's own wildcard grant on "username_%" (from
        provision_personal()) already covers this database the moment it
        exists.

        Returns:
            Dict with the created database name.
        """
        db_name = f"{self._username}_wp"
        self._create_database(db_name)
        return {"username": self._username, "db_name": db_name}

    def provision_shared(self, db_name, grant_to):
        """Create a shared, read-only database and grant access to it.

        Args:
            db_name: The shared database's name.
            grant_to: A Unix group name, or "all" for every student.

        Returns:
            Dict describing what was provisioned.
        """
        self._create_database(db_name)
        self._grant_select_only(db_name, grant_to)
        return {"db_name": db_name, "grant_to": grant_to}

    def provision_seeded(self, template_dbname):
        """Clone a template database into this account's own writable copy.

        Args:
            template_dbname: The template database to clone.

        Returns:
            Dict describing what was provisioned.
        """
        target_db = f"{self._username}_{template_dbname}"
        self._clone_database(template_dbname, target_db)
        self._grant_full_privileges_on_own_copy(target_db)
        return {"username": self._username, "db_name": target_db}

    def teardown(self):
        """Revoke all grants, drop seeded copies, and remove this MySQL user.

        Returns:
            Dict confirming the teardown.
        """
        self._revoke_all_grants()
        self._drop_seeded_databases()
        self._drop_user()
        return {"username": self._username, "removed": True}

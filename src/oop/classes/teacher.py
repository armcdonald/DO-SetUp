"""Defines Teacher, the OOP representation of a single instructor account.

Account creation and the full-privilege MySQL grant are this class's own
private methods, built directly on `src.core` primitives and
`MySQLConnection` — not imports from procedural's
`provision_teachers.py` — so this class has no dependency on another
paradigm. See DECISIONS.md.
"""
import os
import subprocess

from src.core.email_client import send_email
from src.core.identifiers import assert_safe_identifier
from src.core.secrets_util import generate_password
from src.core.ssh_keys import validate_ssh_public_key

from .mysql_connection import MySQLConnection

#: Teachers belong to every Unix group, unlike students who belong to one.
ALL_UNIX_GROUPS = ("yr1-bits", "yr2-bits", "yr1-sac", "yr2-sac")


class Teacher:
    """A single teacher/instructor, capable of provisioning itself.

    Unlike Student, a Teacher always gets sudo, full MySQL privileges, and
    membership in every Unix group rather than one, per DESIGN.md
    ("Accounts — Teachers").
    """

    def __init__(self, name, email, config, ssh_public_key=None):
        """Initialize a teacher from a roster entry.

        Args:
            name: The teacher's display name.
            email: The teacher's email address.
            config: Merged config dict.
            ssh_public_key: The teacher's submitted public key text, if any.
        """
        self._name = name
        self._email = email
        self._config = config
        self._ssh_public_key = ssh_public_key
        self._username = None
        self._password = None
        self._provisioned = False
        self._connection = MySQLConnection(config)

        if self._ssh_public_key:
            validate_ssh_public_key(self._ssh_public_key)

    @property
    def name(self):
        """Return the teacher's display name."""
        return self._name

    @property
    def username(self):
        """Return the teacher's derived username, computing it on first access."""
        if self._username is None:
            first_name, _, last_name = self._name.partition(" ")
            self._username = (first_name[0] + (last_name or first_name)).lower()
        return self._username

    def _create_sudo_shell_account(self):
        """Create a shell account with sudo for this teacher.

        Account creation itself (`useradd`) has no safe non-subprocess
        equivalent in Python — see DECISIONS.md. List-form argv only
        (never `shell=True`), with the username validated first.

        Raises:
            ValueError: If the username isn't a safe identifier.
            subprocess.CalledProcessError: If `useradd` fails.
        """
        assert_safe_identifier(self.username, label="username")
        subprocess.run(
            ["useradd", "-m", "-s", "/bin/bash", "-G", "sudo", self.username], check=True
        )

        if self._ssh_public_key:
            ssh_dir = f"/home/{self.username}/.ssh"
            os.makedirs(ssh_dir, exist_ok=True)
            with open(os.path.join(ssh_dir, "authorized_keys"), "a") as f:
                f.write(self._ssh_public_key.strip() + "\n")

    def _grant_full_mysql_privileges(self):
        """Grant this teacher full MySQL privileges."""
        self._connection.execute(
            "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
            (self.username, "%", self._password),
        )
        self._connection.execute(
            "GRANT ALL PRIVILEGES ON *.* TO %s@%s;", (self.username, "%")
        )

    def _send_credentials_email(self):
        """Email this teacher their account credentials."""
        body = (
            f"Your ITAS instructor account is ready.\n\n"
            f"Username: {self.username}\n"
            f"MySQL password: {self._password}\n"
        )
        send_email(self._email, "Your ITAS instructor account is ready", body, self._config)

    def provision(self, dry_run=False):
        """Provision this teacher's sudo account, Unix groups, and MySQL privileges.

        Args:
            dry_run: If True, skip all side effects and just report the plan.

        Returns:
            Dict describing what was (or would be) provisioned.
        """
        result = {
            "username": self.username,
            "name": self._name,
            "email": self._email,
            "sudo": True,
            "unix_groups": list(ALL_UNIX_GROUPS),
            "dry_run": dry_run,
        }

        if dry_run:
            return result

        self._password = generate_password()
        self._create_sudo_shell_account()
        self._grant_full_mysql_privileges()
        self._send_credentials_email()
        self._provisioned = True

        result["password"] = self._password
        return result

    @property
    def is_provisioned(self):
        """Return True once provision() has completed a real (non-dry-run) run."""
        return self._provisioned

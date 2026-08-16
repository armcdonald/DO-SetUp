"""Defines Student, the OOP representation of a single student account.

Account creation, Docker socket scoping, MySQL provisioning, and
credential email are this class's own private methods, built directly
on `src.core` primitives — not imports from procedural's
`provision_students.py` — so this class has no dependency on another
paradigm. See DECISIONS.md.
"""
import json
import os
import subprocess

from src.core.email_client import send_email
from src.core.identifiers import assert_safe_identifier

from .mysql_account import MySQLAccount


class Student:
    """A single student, capable of provisioning itself.

    Holds a student's roster data and, once given a username, knows how
    to create its own shell account, scope its Docker socket proxy
    access, create its MySQL user/database, and email its credentials —
    per DESIGN.md's OOP intent of self-provisioning domain objects.
    """

    def __init__(self, name, email, roster_key, config, ssh_public_key=None):
        """Initialize a student from a roster entry.

        Args:
            name: The student's display name.
            email: The student's email address.
            roster_key: The roster key they were listed under (e.g. "yr1-bits").
            config: Merged config dict.
            ssh_public_key: The student's submitted public key text, if any.
        """
        self._name = name
        self._email = email
        self._roster_key = roster_key
        self._config = config
        self._ssh_public_key = ssh_public_key
        self._username = None
        self._password = None
        self._provisioned = False

    @property
    def name(self):
        """Return the student's display name."""
        return self._name

    @property
    def email(self):
        """Return the student's email address."""
        return self._email

    @property
    def unix_group(self):
        """Return the Unix group this student belongs to (their roster key)."""
        return self._roster_key

    @property
    def username(self):
        """Return the student's assigned username, or None if not yet assigned."""
        return self._username

    def assign_username(self, username_generator, existing_usernames=None):
        """Assign this student a collision-free username.

        Args:
            username_generator: A UsernameGenerator instance.
            existing_usernames: Optional extra set of usernames to avoid.

        Returns:
            The assigned username.
        """
        first_name, _, last_name = self._name.partition(" ")
        self._username = username_generator.generate(
            first_name, last_name or first_name, existing_usernames
        )
        return self._username

    def _create_shell_account(self):
        """Create a real, non-sudo shell account for this student.

        Account creation itself (`useradd`) has no safe non-subprocess
        equivalent in Python — see DECISIONS.md for why this is the one
        place this class still shells out, and why it's safe: list-form
        argv (never `shell=True`), and the username has already passed
        through both `UsernameGenerator`'s deterministic,
        character-restricted algorithm and `assert_safe_identifier`
        before it ever reaches `subprocess.run`.

        Raises:
            ValueError: If the username isn't a safe identifier.
            subprocess.CalledProcessError: If `useradd` fails.
        """
        assert_safe_identifier(self._username, label="username")
        subprocess.run(["useradd", "-m", "-s", "/bin/bash", self._username], check=True)

        if self._ssh_public_key:
            ssh_dir = f"/home/{self._username}/.ssh"
            os.makedirs(ssh_dir, exist_ok=True)
            with open(os.path.join(ssh_dir, "authorized_keys"), "a") as f:
                f.write(self._ssh_public_key.strip() + "\n")

    def _configure_docker_socket_proxy(self):
        """Scope this student's Docker socket access to only their own containers.

        Writes this student's entry into the Tecnativa docker-socket-proxy's
        per-user scope directory, so the proxy can enforce that they only
        see and manage containers with their own username prefix — per
        DESIGN.md ("Networking / Security"). Pure file I/O; never touches
        Docker directly.
        """
        assert_safe_identifier(self._username, label="username")
        scope_dir = self._config.get("docker_socket_proxy_scope_dir", "/etc/itas/docker-scopes")
        os.makedirs(scope_dir, exist_ok=True)
        scope_file = os.path.join(scope_dir, f"{self._username}.json")
        with open(scope_file, "w") as f:
            json.dump(
                {"username": self._username, "allowed_container_prefix": f"{self._username}_"}, f
            )

    def _create_mysql_user_and_db(self):
        """Create this student's default MySQL user, database, and wildcard grant.

        Delegates to a `MySQLAccount`, so there's exactly one OOP-owned
        implementation of the personal-account grant pattern, shared
        between this class and `MySQLProvisioner`.
        """
        account = MySQLAccount(self._username, config=self._config)
        account.provision_personal()
        self._password = account.password

    def _send_credentials_email(self):
        """Email this student their account credentials."""
        domain = self._config.get("domain", "appdev.itas.ca")
        body = (
            f"Your ITAS environment is ready.\n\n"
            f"Username: {self._username}\n"
            f"MySQL password: {self._password}\n"
            f"Static site: https://{domain}/~{self._username}\n"
        )
        send_email(self._email, "Your ITAS account is ready", body, self._config)

    def provision(self, dry_run=False):
        """Provision this student's account, Docker scoping, MySQL, and email.

        Args:
            dry_run: If True, skip all side effects and just report the plan.

        Returns:
            Dict describing what was (or would be) provisioned.
        """
        if self._username is None:
            raise ValueError("Cannot provision a student before assigning a username.")

        result = {
            "username": self._username,
            "name": self._name,
            "email": self._email,
            "unix_group": self._roster_key,
            "dry_run": dry_run,
        }

        if dry_run:
            return result

        self._create_shell_account()
        self._configure_docker_socket_proxy()
        self._create_mysql_user_and_db()
        self._send_credentials_email()
        self._provisioned = True

        result["password"] = self._password
        return result

    @property
    def is_provisioned(self):
        """Return True once provision() has completed a real (non-dry-run) run."""
        return self._provisioned

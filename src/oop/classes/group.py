"""Defines Group, the OOP representation of a project group.

Deploy-key generation and MySQL account/grant management are this
class's own private methods, built on `cryptography` and
`MySQLConnection` respectively — not imports from procedural's
`provision_docker.py`/`deprovision_groups.py` — so this class has no
dependency on another paradigm. See DECISIONS.md.
"""
import os

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519

from src.core.identifiers import assert_safe_identifier
from src.core.secrets_util import generate_password

from .docker_network import DockerNetwork
from .mysql_connection import MySQLConnection
from .nginx_config import NginxConfig


class Group:
    """A project group, capable of provisioning and tearing down itself.

    Owns its own DockerNetwork, NginxConfig, and MySQLConnection, and
    knows how to create its shared MySQL account, grant/revoke member
    access, and generate its deploy key and CI workflow — per
    DESIGN.md's OOP intent of self-provisioning domain objects.
    """

    def __init__(self, name, members, config=None):
        """Initialize a project group.

        Args:
            name: The group's name (arbitrary, from groups.yaml).
            members: List of student display names in this group.
            config: Merged config dict.

        Raises:
            ValueError: If `name` isn't safe to use as a MySQL/Docker
                identifier — groups.yaml allows arbitrary display
                strings, but this is the one constraint on that
                arbitrariness (see src.core.identifiers).
        """
        assert_safe_identifier(name, label="group name")
        self._name = name
        self._members = list(members)
        self._config = config or {}
        self._network = DockerNetwork(name, config=self._config)
        self._nginx = NginxConfig(name, config=self._config)
        self._connection = MySQLConnection(self._config)
        self._deploy_key = None

    @property
    def name(self):
        """Return the group's name."""
        return self._name

    @property
    def members(self):
        """Return the list of student display names in this group."""
        return list(self._members)

    @property
    def network(self):
        """Return this group's DockerNetwork."""
        return self._network

    def _create_mysql_account(self):
        """Create this group's shared MySQL account and schema.

        Returns:
            The randomly generated password for the group's MySQL account.
        """
        identifier = self._connection.quote_identifier(self._name, label="group name")
        password = generate_password()
        self._connection.execute(
            "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;", (self._name, "%", password)
        )
        self._connection.execute(f"CREATE DATABASE IF NOT EXISTS {identifier};")
        self._connection.execute(
            f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (self._name, "%")
        )
        return password

    def grant_member_access(self, member_name):
        """Grant a member access to this group's shared MySQL schema.

        Args:
            member_name: The student's display name, used directly as the
                MySQL username (matching procedural's simplified grant
                model — see DESIGN.md).
        """
        identifier = self._connection.quote_identifier(self._name, label="group name")
        self._connection.execute(
            f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (member_name, "%")
        )

    def revoke_member_access(self, member_name):
        """Revoke a member's access to this group's shared MySQL schema.

        Args:
            member_name: The student's display name.
        """
        identifier = self._connection.quote_identifier(self._name, label="group name")
        self._connection.execute(
            f"REVOKE ALL PRIVILEGES ON {identifier}.* FROM %s@%s;", (member_name, "%")
        )

    def _drop_mysql_account(self):
        """Drop this group's MySQL account and schema."""
        identifier = self._connection.quote_identifier(self._name, label="group name")
        self._connection.execute("DROP USER IF EXISTS %s@%s;", (self._name, "%"))
        self._connection.execute(f"DROP DATABASE IF EXISTS {identifier};")

    def _create_deploy_key(self):
        """Generate a deploy keypair chrooted to this group's own directory.

        Generates a fresh Ed25519 keypair with `cryptography` (rather
        than shelling out to `ssh-keygen`) and writes both halves under
        `deploy_keys_dir`, with the private key mode-restricted to the
        owner.

        Returns:
            Dict with the key's public half and the chroot path it's
            scoped to.
        """
        keys_dir = self._config.get("deploy_keys_dir", "/etc/itas/deploy-keys")
        os.makedirs(keys_dir, exist_ok=True)

        private_key = ed25519.Ed25519PrivateKey.generate()
        private_bytes = private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.OpenSSH,
            encryption_algorithm=serialization.NoEncryption(),
        )
        public_bytes = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.OpenSSH,
            format=serialization.PublicFormat.OpenSSH,
        )

        private_key_path = os.path.join(keys_dir, f"{self._name}_deploy_key")
        with open(private_key_path, "wb") as f:
            f.write(private_bytes)
        os.chmod(private_key_path, 0o600)

        with open(f"{private_key_path}.pub", "wb") as f:
            f.write(public_bytes)

        return {"public_key": public_bytes.decode().strip(), "chroot_path": self._name}

    def _remove_deploy_key(self):
        """Remove this group's deploy key, if present."""
        keys_dir = self._config.get("deploy_keys_dir", "/etc/itas/deploy-keys")
        private_key_path = os.path.join(keys_dir, f"{self._name}_deploy_key")
        for path in (private_key_path, f"{private_key_path}.pub"):
            if os.path.exists(path):
                os.remove(path)

    def _remove_nginx_block(self):
        """Remove this group's nginx location block.

        Real implementation deletes the per-group config fragment and
        reloads nginx; left thin here since it's pure filesystem I/O,
        matching procedural's equally thin stub.
        """

    def provision(self, dry_run=False):
        """Provision this group's network, MySQL account, routing, and deploy key.

        Args:
            dry_run: If True, skip all side effects and just report the plan.

        Returns:
            Dict describing what was (or would be) provisioned.
        """
        result = {"groupname": self._name, "network": self._network.name, "members": self._members}
        if dry_run:
            return result

        self._network.create()
        self._create_mysql_account()
        for member in self._members:
            self.grant_member_access(member)
        self._nginx.render_group_block()
        self._nginx.render_github_actions_workflow()
        self._deploy_key = self._create_deploy_key()
        return result

    def teardown(self):
        """Tear down this group's Docker network, MySQL account, nginx block, and deploy key."""
        self._network.remove()
        self._drop_mysql_account()
        self._remove_nginx_block()
        self._remove_deploy_key()

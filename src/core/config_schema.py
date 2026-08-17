"""The one schema for config.yaml and roster entries, shared by all three paradigms.

Defined once so a typo'd config key or a malformed roster entry produces
the same clear error regardless of which paradigm's script caught it. See
DECISIONS.md.
"""
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr


class ConfigModel(BaseModel):
    """Schema and defaults for the merged configuration every script reads.

    `extra="forbid"` is intentional: a typo'd key in config.yaml (e.g.
    `mysql_hots`) fails loudly at startup instead of silently falling back
    to the built-in default.
    """

    model_config = ConfigDict(extra="forbid")

    domain: str = "appdev.itas.ca"
    smtp_relay: str = "smtp.office365.com"
    smtp_port: int = 587
    smtp_username: Optional[str] = None
    smtp_password: Optional[str] = None
    from_address: Optional[str] = None
    admin_email: Optional[str] = None
    archive_path: str = "/mnt/offsite-archive/itas"
    mysql_host: str = "127.0.0.1"
    mysql_port: int = 3306
    mysql_root_user: str = "root"
    #: Name of the environment variable holding the MySQL root password —
    #: deliberately not a plaintext config.yaml field.
    mysql_root_password_env: str = "MYSQL_ROOT_PASSWORD"
    docker_socket_path: str = "/var/run/docker.sock"
    docker_socket_proxy_scope_dir: str = "/etc/itas/docker-scopes"
    deploy_keys_dir: str = "/etc/itas/deploy-keys"
    nginx_config_path: str = "/etc/nginx/conf.d/itas"
    archive_retention_years: int = 2
    max_containers_per_student: int = 9
    container_cpu_limit: str = "1.0"
    container_memory_limit: str = "512m"
    container_pids_limit: int = 100


#: Built-in fallback values used when no config file is supplied at all,
#: derived from ConfigModel's own field defaults so there's one source of truth.
BUILTIN_DEFAULTS = ConfigModel().model_dump()


class RosterEntryModel(BaseModel):
    """Schema for a single roster.yaml / teacher roster entry."""

    model_config = ConfigDict(extra="forbid")

    name: str
    email: EmailStr
    ssh_public_key: Optional[str] = None
    #: Opt-in per DESIGN.md — not every student needs a WordPress instance.
    wordpress: bool = False

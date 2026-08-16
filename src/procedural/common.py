"""Procedural-style facade over src/core — free functions, no classes.

Every function here is a thin wrapper (in most cases a straight
re-export) of the paradigm-neutral implementation in `src/core`. This
module exists so procedural scripts can `from src.procedural.common
import X` and get the procedural "voice" (plain functions, closest to
bash-script thinking, per DESIGN.md) without duplicating the actual
rules — see DECISIONS.md for why the rules themselves live in
`src/core` instead of being copied three times.
"""
from src.core.config_loading import load_config
from src.core.config_schema import BUILTIN_DEFAULTS, ConfigModel, RosterEntryModel
from src.core.identifiers import assert_safe_identifier
from src.core.naming import generate_username
from src.core.secrets_util import generate_password
from src.core.ssh_keys import ALLOWED_SSH_KEY_TYPES, validate_ssh_public_key
from src.core.text_matching import fuzzy_match
from src.core.email_client import send_email

__all__ = [
    "ALLOWED_SSH_KEY_TYPES",
    "BUILTIN_DEFAULTS",
    "ConfigModel",
    "RosterEntryModel",
    "assert_safe_identifier",
    "fuzzy_match",
    "generate_password",
    "generate_username",
    "load_config",
    "send_email",
    "validate_ssh_public_key",
]

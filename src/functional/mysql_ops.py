"""Functional paradigm's MySQL edge functions for group accounts.

Free functions taking plain arguments, built directly on
`src.core.mysql_engine`/`src.core.identifiers` — not imports from
procedural's `provision_docker.py` — so the functional paradigm has no
dependency on another paradigm. Grant statements match procedural's
and OOP's byte-for-byte, since DESIGN.md requires all three paradigms
to produce identical results and differ only in structure. See
DECISIONS.md.
"""
from src.core.identifiers import assert_safe_identifier
from src.core.mysql_engine import execute
from src.core.secrets_util import generate_password


def _quote_identifier(name, label="identifier"):
    """Validate and backtick-quote a name for use as a SQL identifier.

    Args:
        name: The database/user/table name to quote.
        label: What to call it in the error message if invalid.

    Returns:
        The name wrapped in backticks, safe to splice into SQL text.
    """
    assert_safe_identifier(name, label=label)
    return f"`{name}`"


def create_group_mysql_account(groupname, config=None):
    """Create a project group's shared MySQL account and schema.

    Args:
        groupname: The project group's name.
        config: Merged config dict.

    Returns:
        The randomly generated password for the group's MySQL account.
    """
    identifier = _quote_identifier(groupname, label="group name")
    password = generate_password()
    execute(
        "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
        (groupname, "%", password),
        config=config,
    )
    execute(f"CREATE DATABASE IF NOT EXISTS {identifier};", config=config)
    execute(f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (groupname, "%"), config=config)
    return password


def create_wordpress_database(username, config=None):
    """Create the dedicated database for a student's opt-in WordPress instance.

    Only creates "username_wp" — no separate MySQL user or grant, since
    the student's personal account (provisioned by provision_students.py)
    already holds a wildcard grant on "username_%" that covers this
    database the moment it exists.

    Args:
        username: The student's username.
        config: Merged config dict.

    Returns:
        The created database name.
    """
    db_name = f"{username}_wp"
    identifier = _quote_identifier(db_name, label="database name")
    execute(f"CREATE DATABASE IF NOT EXISTS {identifier};", config=config)
    return db_name


def grant_group_mysql_access(member_name, groupname, config=None):
    """Grant an individual group member access to the group's MySQL schema.

    Args:
        member_name: The student's display name, used directly as the
            MySQL username (matching procedural's simplified grant
            model — see DESIGN.md).
        groupname: The project group's name.
        config: Merged config dict.
    """
    identifier = _quote_identifier(groupname, label="group name")
    execute(f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (member_name, "%"), config=config)

"""Procedural-style facade over src/core's PyMySQL connection layer.

`get_connection`, `execute`, and `fetch_all` are straight re-exports of
`src.core.mysql_engine` — there's exactly one correct way to open a
connection and run a parameterized query, so there's nothing
paradigm-specific to add here. `quote_identifier` is the one genuinely
procedural-flavored addition: a small free function, in the same plain
style as the rest of this paradigm, built on `core.identifiers`.

See DECISIONS.md for why the connection layer itself lives in
`src/core` while grant-pattern business logic (in provision_mysql.py)
does not.
"""
from src.core.identifiers import assert_safe_identifier
from src.core.mysql_engine import execute, fetch_all, get_connection

__all__ = ["execute", "fetch_all", "get_connection", "quote_identifier"]


def quote_identifier(name, label="identifier"):
    """Validate and backtick-quote a name for use as a SQL identifier.

    Args:
        name: The database/user/table name to quote.
        label: What to call it in the error message if invalid.

    Returns:
        The name wrapped in backticks, safe to splice into SQL text.

    Raises:
        ValueError: If `name` isn't a safe identifier (see
            core.identifiers.assert_safe_identifier).
    """
    assert_safe_identifier(name, label=label)
    return f"`{name}`"

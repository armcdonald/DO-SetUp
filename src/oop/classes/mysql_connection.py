"""Defines MySQLConnection, the OOP wrapper around the core PyMySQL layer.

This is OOP's equivalent of procedural's `mysql_client.py` — an
idiomatically-styled facade over `src.core.mysql_engine`, the one
paradigm-neutral connection/execution layer every paradigm shares. See
DECISIONS.md for why the raw connection handling lives in `src/core`
while everything built on top of it (grant patterns, account
lifecycle) is implemented independently per paradigm.
"""
from src.core.identifiers import assert_safe_identifier
from src.core.mysql_engine import execute, fetch_all


class MySQLConnection:
    """An object-oriented handle onto the self-hosted MySQL instance.

    Bundles a merged config with the connection/execution primitives so
    OOP classes can hold a `MySQLConnection` instance rather than
    threading a raw config dict through every call, and so identifier
    quoting lives next to the calls that need it.
    """

    def __init__(self, config=None):
        """Initialize a connection handle bound to a given config.

        Args:
            config: Merged config dict; reads `mysql_host`, `mysql_port`,
                `mysql_root_user`, `mysql_root_password_env`.
        """
        self._config = config or {}

    @property
    def config(self):
        """Return the merged config dict this connection was built with."""
        return self._config

    def execute(self, sql, params=None):
        """Execute a single SQL statement with parameterized values.

        Args:
            sql: The SQL statement, with `%s` placeholders for any values.
            params: Sequence of values to substitute for the placeholders.
        """
        execute(sql, params=params, config=self._config)

    def fetch_all(self, sql, params=None):
        """Execute a SQL query and return every row.

        Args:
            sql: The SQL statement, with `%s` placeholders for any values.
            params: Sequence of values to substitute for the placeholders.

        Returns:
            A list of result rows (tuples).
        """
        return fetch_all(sql, params=params, config=self._config)

    def quote_identifier(self, name, label="identifier"):
        """Validate and backtick-quote a name for use as a SQL identifier.

        Args:
            name: The database/user/table name to quote.
            label: What to call it in the error message if invalid.

        Returns:
            The name wrapped in backticks, safe to splice into SQL text.

        Raises:
            ValueError: If `name` isn't a safe identifier.
        """
        assert_safe_identifier(name, label=label)
        return f"`{name}`"

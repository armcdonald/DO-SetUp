"""The one PyMySQL connection/execution layer, shared by all three paradigms.

Raw connection handling and parameterized-query execution against the
self-hosted MySQL instance. Deliberately minimal — it knows nothing about
grant patterns, wildcard escaping, or any other provisioning business
logic; that lives in each paradigm's own MySQL script/class, built on top
of this. See DECISIONS.md for why the connection layer itself is core
while the business logic on top of it isn't.
"""
import os

import pymysql
import pymysql.cursors


def get_connection(config):
    """Open a connection to the self-hosted MySQL instance as the root user.

    The root password is never read from config.yaml directly — only the
    *name* of the environment variable that holds it
    (`mysql_root_password_env`, default `MYSQL_ROOT_PASSWORD`) is
    configurable, so the password itself doesn't end up committed to a
    YAML file.

    Args:
        config: Merged config dict; reads `mysql_host`, `mysql_port`,
            `mysql_root_user`, `mysql_root_password_env`.

    Returns:
        An open pymysql.Connection with autocommit enabled.
    """
    config = config or {}
    password_env_var = config.get("mysql_root_password_env", "MYSQL_ROOT_PASSWORD")
    return pymysql.connect(
        host=config.get("mysql_host", "127.0.0.1"),
        port=int(config.get("mysql_port", 3306)),
        user=config.get("mysql_root_user", "root"),
        password=os.environ.get(password_env_var, ""),
        autocommit=True,
        cursorclass=pymysql.cursors.Cursor,
    )


def execute(sql, params=None, config=None):
    """Execute a single SQL statement with parameterized values.

    Args:
        sql: The SQL statement, with `%s` placeholders for any values.
        params: Sequence of values to substitute for the placeholders, if any.
        config: Merged config dict.
    """
    connection = get_connection(config)
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
    finally:
        connection.close()


def fetch_all(sql, params=None, config=None):
    """Execute a SQL query and return every row.

    Args:
        sql: The SQL statement, with `%s` placeholders for any values.
        params: Sequence of values to substitute for the placeholders, if any.
        config: Merged config dict.

    Returns:
        A list of result rows (tuples).
    """
    connection = get_connection(config)
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or ())
            return list(cursor.fetchall())
    finally:
        connection.close()

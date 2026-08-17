"""Procedural script: provision personal, shared, and seeded MySQL databases.

Personal databases are one per student with a wildcard grant. Shared
databases are read-only and can be granted to a Unix group or to every
student. Seeded databases clone a template per student for exercises like
midterms. See DESIGN.md ("MySQL") and DECISIONS.md for why this talks to
MySQL via PyMySQL (src/procedural/mysql_client.py) with parameterized
queries instead of shelling out to the `mysql` CLI.

The one deliberate exception is `clone_database`, which still shells out
to `mysqldump`/`mysql` for the actual dump/restore — there's no pure-
Python equivalent that reliably reproduces a full schema+data dump. Both
calls use argv lists (never `shell=True`), validated identifiers, and
pass the root password via the `MYSQL_PWD` environment variable rather
than a command-line flag, so it never appears in `ps` output.

Run directly as:
    uv run src/procedural/provision_mysql.py --mode personal --roster FILE ...
    uv run src/procedural/provision_mysql.py --mode shared --template DBNAME ...
    uv run src/procedural/provision_mysql.py --mode seeded --template DBNAME --roster FILE ...
"""
import argparse
import os
import re
import subprocess

from src.procedural import mysql_client
from src.procedural.common import assert_safe_identifier, generate_password, load_config

#: Wildcard grant patterns are always "{safe_identifier}_%" in this codebase —
#: never taken verbatim from external input — so this is a narrow, specific
#: allowance rather than a general escape hatch.
_WILDCARD_GRANT_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*_%$")


def create_mysql_user(username, password, config=None):
    """Create a MySQL user account.

    Args:
        username: The MySQL username to create.
        password: The account's password.
        config: Merged config dict.
    """
    mysql_client.execute(
        "CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s;",
        (username, "%", password),
        config=config,
    )


def create_mysql_database(db_name, config=None):
    """Create a MySQL database if it doesn't already exist.

    Args:
        db_name: The database name to create.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(db_name, label="database name")
    mysql_client.execute(f"CREATE DATABASE IF NOT EXISTS {identifier};", config=config)


def grant_wildcard_privileges(username, db_pattern, config=None):
    """Grant a user full privileges on every database matching a wildcard pattern.

    Args:
        username: The MySQL username to grant privileges to.
        db_pattern: A pattern of the form "username_%" (the only wildcard
            shape this codebase generates).
        config: Merged config dict.

    Raises:
        ValueError: If `db_pattern` isn't of the expected "safe_identifier_%" shape.
    """
    if not _WILDCARD_GRANT_PATTERN.match(db_pattern):
        raise ValueError(
            f"db_pattern {db_pattern!r} must be a safe identifier followed by '_%'."
        )
    base = db_pattern[:-2]  # strip trailing "_%"
    assert_safe_identifier(base, label="username")
    escaped_pattern = f"{base}\\_%"  # literal underscore, wildcard %
    mysql_client.execute(
        f"GRANT ALL PRIVILEGES ON `{escaped_pattern}`.* TO %s@%s;",
        (username, "%"),
        config=config,
    )


def grant_select_only(db_name, grant_to, config=None):
    """Grant SELECT-only access to a shared database.

    Args:
        db_name: The shared database's name.
        grant_to: A Unix group name, or the literal string "all" for every student.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(db_name, label="database name")
    if grant_to == "all":
        grantee = "itas_all_students"
    else:
        assert_safe_identifier(grant_to, label="grant target")
        grantee = grant_to
    mysql_client.execute(
        f"GRANT SELECT ON {identifier}.* TO %s@%s;", (grantee, "%"), config=config
    )


def clone_database(source_db, target_db, config=None):
    """Clone a template database into a new per-student copy.

    Shells out to `mysqldump`/`mysql` — see module docstring for why this
    is the one deliberate exception to "no subprocess" in this file.

    Args:
        source_db: The template database's name.
        target_db: The new database's name (typically "username_templatename").
        config: Merged config dict.
    """
    assert_safe_identifier(source_db, label="source database name")
    assert_safe_identifier(target_db, label="target database name")

    config = config or {}
    host = str(config.get("mysql_host", "127.0.0.1"))
    port = str(config.get("mysql_port", 3306))
    user = config.get("mysql_root_user", "root")
    password_env_var = config.get("mysql_root_password_env", "MYSQL_ROOT_PASSWORD")
    env = {**os.environ, "MYSQL_PWD": os.environ.get(password_env_var, "")}

    dump = subprocess.run(
        ["mysqldump", "-h", host, "-P", port, "-u", user, source_db],
        check=True, capture_output=True, text=True, env=env,
    )
    create_mysql_database(target_db, config)
    subprocess.run(
        ["mysql", "-h", host, "-P", port, "-u", user, target_db],
        input=dump.stdout, text=True, check=True, env=env,
    )


def grant_full_privileges_on_own_copy(username, db_name, config=None):
    """Grant a student full read/write access to their own seeded database copy.

    Args:
        username: The student's MySQL username.
        db_name: The student's cloned database name.
        config: Merged config dict.
    """
    identifier = mysql_client.quote_identifier(db_name, label="database name")
    mysql_client.execute(
        f"GRANT ALL PRIVILEGES ON {identifier}.* TO %s@%s;", (username, "%"), config=config
    )


def drop_mysql_user(username, config=None):
    """Drop a MySQL user account.

    Args:
        username: The MySQL username to drop.
        config: Merged config dict.
    """
    mysql_client.execute("DROP USER IF EXISTS %s@%s;", (username, "%"), config=config)


def drop_seeded_databases(username, config=None):
    """Drop every seeded database copy belonging to a student.

    Args:
        username: The student's username (used as the database name prefix).
        config: Merged config dict.
    """
    assert_safe_identifier(username, label="username")
    rows = mysql_client.fetch_all(
        "SHOW DATABASES LIKE %s;", (f"{username}\\_%",), config=config
    )
    for (db_name,) in rows:
        identifier = mysql_client.quote_identifier(db_name, label="database name")
        mysql_client.execute(f"DROP DATABASE IF EXISTS {identifier};", config=config)


def revoke_all_grants(username, config=None):
    """Revoke every grant held by a MySQL user, ahead of dropping the account.

    Args:
        username: The MySQL username to revoke grants from.
        config: Merged config dict.
    """
    mysql_client.execute(
        "REVOKE ALL PRIVILEGES, GRANT OPTION FROM %s@%s;", (username, "%"), config=config
    )


def provision_personal_db(username, config, dry_run=False):
    """Provision a student's default database and wildcard grant.

    Args:
        username: The student's username.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict with the created database name and generated password (unless
        dry_run).
    """
    db_name = f"{username}_db"
    if dry_run:
        return {"username": username, "db_name": db_name, "dry_run": True}

    password = generate_password()
    create_mysql_user(username, password, config)
    create_mysql_database(db_name)
    grant_wildcard_privileges(username, f"{username}_%")
    return {"username": username, "db_name": db_name, "password": password}


def provision_wordpress_db(username, config, dry_run=False):
    """Provision the dedicated database for a student's opt-in WordPress instance.

    Only creates "username_wp" — no separate MySQL user or grant is issued,
    since the student's personal account already holds a wildcard grant on
    "username_%" (from provision_personal_db / create_mysql_user_and_db),
    which already covers this database the moment it exists.

    Args:
        username: The student's username.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict with the created database name (unless dry_run).
    """
    db_name = f"{username}_wp"
    if dry_run:
        return {"username": username, "db_name": db_name, "dry_run": True}

    create_mysql_database(db_name, config)
    return {"username": username, "db_name": db_name}


def provision_shared_db(dbname, grant_to, config, dry_run=False):
    """Provision a shared, read-only database.

    Args:
        dbname: The shared database's name.
        grant_to: A Unix group name, or "all" for every student.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict describing what was (or would be) provisioned.
    """
    if dry_run:
        return {"db_name": dbname, "grant_to": grant_to, "dry_run": True}

    create_mysql_database(dbname)
    grant_select_only(dbname, grant_to)
    return {"db_name": dbname, "grant_to": grant_to}


def provision_seeded_db(username, template_dbname, config, dry_run=False):
    """Clone a template database into a student's own writable copy.

    Args:
        username: The student's username.
        template_dbname: The template database to clone.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict describing what was (or would be) provisioned.
    """
    target_db = f"{username}_{template_dbname}"
    if dry_run:
        return {"username": username, "db_name": target_db, "dry_run": True}

    clone_database(template_dbname, target_db)
    grant_full_privileges_on_own_copy(username, target_db)
    return {"username": username, "db_name": target_db}


def teardown(username_or_dbname, config, dry_run=False):
    """Revoke grants, drop seeded copies, and remove a student's MySQL user.

    Args:
        username_or_dbname: The student's MySQL username.
        config: Merged config dict.
        dry_run: If True, skip all side effects.

    Returns:
        Dict confirming the teardown (or preview).
    """
    if dry_run:
        return {"username": username_or_dbname, "dry_run": True}

    revoke_all_grants(username_or_dbname, config)
    drop_seeded_databases(username_or_dbname, config)
    drop_mysql_user(username_or_dbname, config)
    return {"username": username_or_dbname, "removed": True}


def main():
    """CLI entry point: parse arguments and provision or tear down MySQL access."""
    parser = argparse.ArgumentParser(description="Provision ITAS MySQL databases.")
    parser.add_argument("--mode", choices=["personal", "shared", "seeded"], default="personal")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--template", dest="template_dbname", default=None)
    parser.add_argument("--group", dest="groupname", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--teardown", dest="teardown_target", default=None)
    args = parser.parse_args()

    config = load_config(args.config_path)

    if args.teardown_target:
        result = teardown(args.teardown_target, config, dry_run=args.dry_run)
        print(result)
        return

    print(f"Run with --mode {args.mode} against a roster/template as documented in ADMIN-GUIDE.md.")


if __name__ == "__main__":
    main()

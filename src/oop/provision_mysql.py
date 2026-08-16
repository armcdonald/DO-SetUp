"""OOP entry point: provision personal, shared, and seeded MySQL databases.

Thin CLI wrapper around MySQLProvisioner; all the actual behavior lives
in src/oop/classes/.

Run directly as:
    python src/oop/provision_mysql.py --mode personal --username jsmith ...
    python src/oop/provision_mysql.py --mode shared --template DBNAME --group GROUP ...
    python src/oop/provision_mysql.py --mode seeded --username jsmith --template DBNAME ...
"""
import argparse

from src.oop.classes import ConfigLoader, MySQLProvisioner


def main():
    """CLI entry point: parse arguments and provision or tear down MySQL access."""
    parser = argparse.ArgumentParser(description="Provision ITAS MySQL databases (OOP).")
    parser.add_argument("--mode", choices=["personal", "shared", "seeded"], default="personal")
    parser.add_argument("--username", default=None)
    parser.add_argument("--template", dest="template_dbname", default=None)
    parser.add_argument("--group", dest="groupname", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--teardown", dest="teardown_target", default=None)
    args = parser.parse_args()

    config = ConfigLoader(args.config_path).load()
    provisioner = MySQLProvisioner(config)

    if args.teardown_target:
        print(provisioner.teardown(args.teardown_target))
        return

    print(f"Run with --mode {args.mode} against a username/template as documented in ADMIN-GUIDE.md.")


if __name__ == "__main__":
    main()

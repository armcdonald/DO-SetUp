"""OOP entry point: provision student accounts from a roster.

Thin CLI wrapper around StudentProvisioner; all the actual behavior lives
in src/oop/classes/. See DESIGN.md ("Script delivery — three paradigms").

Run directly as:
    python src/oop/provision_students.py [--roster FILE] [--domain SUBDOMAIN]
        [--config FILE] [--dry-run]
"""
import argparse

from src.oop.classes import ConfigLoader, StudentProvisioner


def main():
    """CLI entry point: parse arguments and provision the given roster."""
    parser = argparse.ArgumentParser(description="Provision ITAS student accounts (OOP).")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = ConfigLoader(args.config_path, cli_overrides={"domain": args.domain}).load()
    provisioner = StudentProvisioner(config)
    results = provisioner.provision_from_roster(args.roster, dry_run=args.dry_run)

    for result in results:
        print(f"{result['username']}: {result['name']} ({result['unix_group']})")


if __name__ == "__main__":
    main()

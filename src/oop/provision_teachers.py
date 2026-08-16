"""OOP entry point: provision teacher/instructor accounts.

Thin CLI wrapper around TeacherProvisioner; all the actual behavior lives
in src/oop/classes/.

Run directly as:
    python src/oop/provision_teachers.py [--roster FILE] [--domain SUBDOMAIN]
        [--config FILE] [--dry-run]
"""
import argparse

from src.oop.classes import ConfigLoader, TeacherProvisioner


def main():
    """CLI entry point: parse arguments and provision the given teacher roster."""
    parser = argparse.ArgumentParser(description="Provision ITAS teacher accounts (OOP).")
    parser.add_argument("--roster", default="teacher_roster.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = ConfigLoader(args.config_path, cli_overrides={"domain": args.domain}).load()
    provisioner = TeacherProvisioner(config)
    results = provisioner.provision_from_roster(args.roster, dry_run=args.dry_run)

    for result in results:
        print(f"{result['username']}: {result['name']} (sudo, all groups)")


if __name__ == "__main__":
    main()

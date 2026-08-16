"""OOP entry point: promote continuing students and remove departing students.

Thin CLI wrapper around StudentLifecycleManager; all the actual behavior
lives in src/oop/classes/.

Run directly as:
    python src/oop/deprovision.py --mode promote --students "John Smith" ...
    python src/oop/deprovision.py --mode remove --students "Omar Haddad" [--no-archive]
"""
import argparse

from src.core.roster import load_roster
from src.oop.classes import ConfigLoader, StudentLifecycleManager


def main():
    """CLI entry point: parse arguments and promote or remove named students."""
    parser = argparse.ArgumentParser(description="Promote or remove ITAS student accounts (OOP).")
    parser.add_argument("--mode", choices=["promote", "remove"], default="promote")
    parser.add_argument("--students", nargs="+", required=True, dest="named_students")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--archive", dest="archive", action="store_true", default=True)
    parser.add_argument("--no-archive", dest="archive", action="store_false")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = ConfigLoader(args.config_path).load()
    roster = load_roster(args.roster)
    manager = StudentLifecycleManager(roster, config=config)

    if args.mode == "promote":
        results = manager.promote(args.named_students, dry_run=args.dry_run)
    else:
        results = manager.remove(args.named_students, archive=args.archive, dry_run=args.dry_run)

    for result in results:
        print(result)


if __name__ == "__main__":
    main()

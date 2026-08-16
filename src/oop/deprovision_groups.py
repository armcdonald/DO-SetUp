"""OOP entry point: update or tear down project group membership and resources.

Thin CLI wrapper around GroupLifecycleManager; all the actual behavior
lives in src/oop/classes/.

Run directly as:
    python src/oop/deprovision_groups.py --groups FILE --mode update
    python src/oop/deprovision_groups.py --groups FILE --mode teardown --group NAME --archive
"""
import argparse

import yaml

from src.oop.classes import ConfigLoader, GroupLifecycleManager


def main():
    """CLI entry point: parse arguments and update or tear down group resources."""
    parser = argparse.ArgumentParser(description="Update or tear down ITAS project groups (OOP).")
    parser.add_argument("--groups", required=True)
    parser.add_argument("--previous-groups", default=None)
    parser.add_argument("--mode", choices=["update", "teardown"], default="update")
    parser.add_argument("--group", dest="groupname", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--archive", dest="archive", action="store_true", default=True)
    parser.add_argument("--wipe", dest="archive", action="store_false")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = ConfigLoader(args.config_path).load()
    manager = GroupLifecycleManager(config=config)

    with open(args.groups) as f:
        groups = yaml.safe_load(f) or {}

    if args.mode == "update":
        previous_groups = {}
        if args.previous_groups:
            with open(args.previous_groups) as f:
                previous_groups = yaml.safe_load(f) or {}
        result = manager.update(groups, previous_groups, dry_run=args.dry_run)
    else:
        result = manager.teardown(
            args.groupname, members=groups.get(args.groupname, []),
            archive=args.archive, dry_run=args.dry_run,
        )

    print(result)


if __name__ == "__main__":
    main()

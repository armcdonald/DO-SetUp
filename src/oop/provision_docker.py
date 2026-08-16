"""OOP entry point: provision Docker environments for students and project groups.

Thin CLI wrapper around DockerProvisioner; all the actual behavior lives
in src/oop/classes/.

Run directly as:
    python src/oop/provision_docker.py --mode personal --roster FILE ...
    python src/oop/provision_docker.py --mode group --groups FILE --roster FILE ...
"""
import argparse

from src.oop.classes import ConfigLoader, DockerProvisioner


def main():
    """CLI entry point: parse arguments and provision personal or group Docker environments."""
    parser = argparse.ArgumentParser(description="Provision ITAS Docker environments (OOP).")
    parser.add_argument("--mode", choices=["personal", "group"], default="personal")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--groups", default="groups.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    config = ConfigLoader(args.config_path, cli_overrides={"domain": args.domain}).load()
    provisioner = DockerProvisioner(config)

    if args.mode == "personal":
        results = provisioner.provision_personal(args.roster, dry_run=args.dry_run)
        print(f"Provisioned {len(results)} personal environment(s).")
        return

    output = provisioner.provision_groups(args.groups, roster_path=args.roster, dry_run=args.dry_run)
    cross_reference = output.get("cross_reference", {})
    for name in cross_reference.get("unassigned", []):
        print(f"WARNING: {name} is not assigned to any group")
    for name, suggestion in cross_reference.get("unrecognized", []):
        print(f"UNRECOGNIZED: {name!r} (did you mean {suggestion!r}?)")
    for name in cross_reference.get("multi_group", []):
        print(f"CONFIRM: {name} appears in more than one group")
    print(f"Provisioned {len(output['results'])} group environment(s).")


if __name__ == "__main__":
    main()

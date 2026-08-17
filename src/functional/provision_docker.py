"""Functional script: provision Docker environments for students and project groups.

This is the functional-paradigm sibling of src/procedural/provision_docker.py
and src/oop/provision_docker.py — all three produce identical results (per
DESIGN.md), but this version is structured as a pipeline of pure,
side-effect-free "plan-building" functions (roster/groups data in,
immutable plan data out) with all I/O pushed to the edges: a small set of
"apply_*" functions that take a plan and perform the real Docker/MySQL/
nginx work, built on this paradigm's own `common.py`/`docker_ops.py`/
`mysql_ops.py` (in turn built on `src/core`) rather than on
procedural's script, so this paradigm has no dependency on another one.

Core transformations use `functools.reduce`/`map`/`filter` and return
tuples rather than mutating lists, since a plan built here should never
change after the fact — if the inputs are the same, the output plan is
always the same.

Run directly as:
    python src/functional/provision_docker.py --mode personal --roster FILE ...
    python src/functional/provision_docker.py --mode group --groups FILE --roster FILE ...
"""
import argparse
import functools

import yaml

from src.core.roster import load_roster
from src.functional.common import fuzzy_match, generate_username, load_config
from src.functional.docker_ops import (
    CONTAINER_SLOTS,
    create_deploy_key,
    create_docker_network,
    generate_github_actions_workflow,
    generate_instruction_sheet,
    generate_nginx_container_blocks,
    generate_nginx_group_block,
    generate_nginx_wordpress_block,
    generate_wordpress_compose,
)
from src.functional.mysql_ops import (
    create_group_mysql_account,
    create_wordpress_database,
    grant_group_mysql_access,
)

# --------------------------------------------------------------------------
# Pure core: roster/groups data in, immutable plan data out. No I/O here.
# --------------------------------------------------------------------------


def build_personal_plan(username, wordpress=False):
    """Build the (pure, immutable) provisioning plan for one student's Docker environment.

    Args:
        username: The student's username.
        wordpress: Whether this student is flagged "wordpress: true" in
            roster.yaml — not every student needs an instance.

    Returns:
        An immutable plan dict: {"username", "network", "slots", "wordpress"}.
    """
    return {
        "username": username,
        "network": f"{username}_net",
        "slots": tuple(CONTAINER_SLOTS),
        "wordpress": wordpress,
    }


def _accumulate_personal_plan(accumulator, roster_entry):
    """Reducer step: fold one roster entry into the (plans, seen-usernames) accumulator.

    Args:
        accumulator: A (plans_so_far, existing_usernames) tuple.
        roster_entry: A single roster entry dict with "name".

    Returns:
        The updated (plans_so_far, existing_usernames) tuple with this
        entry's plan appended and its username recorded.
    """
    plans_so_far, existing_usernames = accumulator
    first_name, _, last_name = roster_entry["name"].partition(" ")
    username = generate_username(first_name, last_name or first_name, existing_usernames)
    plan = build_personal_plan(username, wordpress=roster_entry.get("wordpress", False))
    return (plans_so_far + (plan,), existing_usernames | {username})


def build_personal_plans(roster):
    """Build the full, ordered set of personal Docker plans for a roster.

    Args:
        roster: Roster dict as returned by provision_students.load_roster.

    Returns:
        An immutable tuple of plan dicts, one per student, in roster order.
    """
    entries = tuple(
        entry for entries in roster.values() for entry in (entries or [])
    )
    plans, _ = functools.reduce(_accumulate_personal_plan, entries, ((), frozenset()))
    return plans


def build_group_plan(groupname, members):
    """Build the (pure, immutable) provisioning plan for one project group.

    Args:
        groupname: The project group's name.
        members: Iterable of student display names in this group.

    Returns:
        An immutable plan dict: {"groupname", "network", "members"}.
    """
    return {
        "groupname": groupname,
        "network": f"{groupname}_net",
        "members": tuple(members),
    }


def build_group_plans(groups):
    """Build the full set of group Docker plans from groups.yaml content.

    Args:
        groups: Dict mapping group name to list of member names.

    Returns:
        An immutable tuple of plan dicts, one per group.
    """
    return tuple(build_group_plan(name, members) for name, members in groups.items())


def cross_reference_groups(roster_names, groups):
    """Cross-reference groups.yaml membership against the roster (pure).

    Same behavioral contract as the procedural/OOP versions: flags
    unassigned students, unrecognized names (with a fuzzy-match
    suggestion), and students listed in more than one group. Implemented
    here as a chain of map/filter/reduce transformations over immutable
    tuples rather than mutating accumulator variables.

    Args:
        roster_names: Iterable of every student name in the roster.
        groups: Dict mapping group name to list of member names.

    Returns:
        Dict with "unassigned", "unrecognized", and "multi_group" keys,
        each holding an immutable tuple.
    """
    roster_names = tuple(roster_names)
    roster_set = frozenset(roster_names)

    all_memberships = tuple(
        (name, groupname)
        for groupname, members in groups.items()
        for name in members
    )

    known_memberships = tuple(filter(lambda nm: nm[0] in roster_set, all_memberships))
    unrecognized_memberships = tuple(filter(lambda nm: nm[0] not in roster_set, all_memberships))

    membership_counts = functools.reduce(
        lambda acc, nm: {**acc, nm[0]: acc.get(nm[0], 0) + 1},
        known_memberships,
        {},
    )

    unassigned = tuple(filter(lambda name: name not in membership_counts, roster_names))
    multi_group = tuple(name for name, count in membership_counts.items() if count > 1)
    unrecognized = tuple(
        (name, fuzzy_match(name, roster_names)) for name, _ in unrecognized_memberships
    )

    return {"unassigned": unassigned, "unrecognized": unrecognized, "multi_group": multi_group}


# --------------------------------------------------------------------------
# Edges: the only functions in this module that perform real I/O.
# --------------------------------------------------------------------------


def apply_personal_plan(plan, config=None):
    """Apply a personal Docker plan: create the network and render nginx/instructions.

    Args:
        plan: A plan dict as returned by build_personal_plan().
        config: Merged config dict.

    Returns:
        A new dict — the plan, plus "wordpress_db" when `plan["wordpress"]`
        is True. Never mutates the plan passed in.
    """
    create_docker_network(plan["network"])
    generate_nginx_container_blocks(plan["username"], plan["slots"], config)
    generate_instruction_sheet(
        plan["username"], plan["slots"], config, wordpress=plan["wordpress"]
    )

    if not plan["wordpress"]:
        return plan

    create_wordpress_database(plan["username"], config)
    generate_nginx_wordpress_block(plan["username"], config)
    generate_wordpress_compose(plan["username"], config)
    return {**plan, "wordpress_db": f"{plan['username']}_wp"}


def apply_group_plan(plan, config=None):
    """Apply a group Docker plan: create network, MySQL account, routing, and deploy key.

    Args:
        plan: A plan dict as returned by build_group_plan().
        config: Merged config dict.

    Returns:
        The same plan dict, returned for convenience when chaining.
    """
    create_docker_network(plan["network"])
    create_group_mysql_account(plan["groupname"], config)
    for member in plan["members"]:
        grant_group_mysql_access(member, plan["groupname"], config)
    generate_nginx_group_block(plan["groupname"], config)
    generate_github_actions_workflow(plan["groupname"], config)
    create_deploy_key(plan["groupname"], chroot_path=plan["groupname"], config=config)
    return plan


def run(mode, roster_path=None, groups_path=None, domain=None, config_path=None, dry_run=False):
    """Build plans (pure) and, unless dry_run, apply them (I/O at the edge).

    Args:
        mode: "personal" or "group".
        roster_path: Path to roster.yaml (required for both modes).
        groups_path: Path to groups.yaml (required for group mode).
        domain: Optional domain override.
        config_path: Optional path to config.yaml.
        dry_run: If True, return the built plans without applying them.

    Returns:
        Dict with mode-specific results (or plans, if dry_run), plus a
        "cross_reference" key when in group mode with a roster supplied.
    """
    config = load_config(config_path, cli_overrides={"domain": domain})

    if mode == "personal":
        roster = load_roster(roster_path)
        plans = build_personal_plans(roster)
        if dry_run:
            return {"mode": "personal", "plans": plans}
        results = tuple(apply_personal_plan(plan, config) for plan in plans)
        return {"mode": "personal", "results": results}

    if mode == "group":
        with open(groups_path) as f:
            groups = yaml.safe_load(f) or {}
        plans = build_group_plans(groups)

        cross_reference = None
        if roster_path:
            roster = load_roster(roster_path)
            roster_names = tuple(
                entry["name"] for entries in roster.values() for entry in (entries or [])
            )
            cross_reference = cross_reference_groups(roster_names, groups)

        if dry_run:
            return {"mode": "group", "plans": plans, "cross_reference": cross_reference}

        results = tuple(apply_group_plan(plan, config) for plan in plans)
        return {"mode": "group", "results": results, "cross_reference": cross_reference}

    raise ValueError(f"Unknown mode: {mode!r}")


def main():
    """CLI entry point: parse arguments and provision personal or group Docker environments."""
    parser = argparse.ArgumentParser(description="Provision ITAS Docker environments (functional).")
    parser.add_argument("--mode", choices=["personal", "group"], default="personal")
    parser.add_argument("--roster", default="roster.yaml")
    parser.add_argument("--groups", default="groups.yaml")
    parser.add_argument("--domain", default=None)
    parser.add_argument("--config", dest="config_path", default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    result = run(
        args.mode,
        roster_path=args.roster,
        groups_path=args.groups,
        domain=args.domain,
        config_path=args.config_path,
        dry_run=args.dry_run,
    )

    cross_reference = result.get("cross_reference")
    if cross_reference:
        for name in cross_reference["unassigned"]:
            print(f"WARNING: {name} is not assigned to any group")
        for name, suggestion in cross_reference["unrecognized"]:
            print(f"UNRECOGNIZED: {name!r} (did you mean {suggestion!r}?)")
        for name in cross_reference["multi_group"]:
            print(f"CONFIRM: {name} appears in more than one group")

    count = len(result.get("results") or result.get("plans") or ())
    print(f"{'Would provision' if args.dry_run else 'Provisioned'} {count} {args.mode} environment(s).")


if __name__ == "__main__":
    main()

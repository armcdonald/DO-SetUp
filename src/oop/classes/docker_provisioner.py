"""Defines DockerProvisioner, the orchestrator for personal and group Docker environments."""
import yaml

from src.core.naming import generate_username
from src.core.roster import load_roster
from src.core.text_matching import fuzzy_match

from .docker_network import DockerNetwork
from .group import Group
from .mysql_account import MySQLAccount
from .nginx_config import NginxConfig


class DockerProvisioner:
    """Orchestrates provisioning personal and group Docker environments.

    Personal mode builds one DockerNetwork + NginxConfig per student.
    Group mode builds one Group per entry in groups.yaml, after cross-
    referencing membership against the roster to catch typos, unassigned
    students, and duplicate memberships.
    """

    def __init__(self, config):
        """Initialize the provisioner with a merged config.

        Args:
            config: Merged config dict.
        """
        self._config = config
        self._groups = []

    @property
    def groups(self):
        """Return the Group objects built by the last provision_groups() call."""
        return list(self._groups)

    def provision_personal(self, roster_path, dry_run=False):
        """Provision a personal Docker environment for every student in the roster.

        Args:
            roster_path: Path to roster.yaml.
            dry_run: If True, preview only.

        Returns:
            List of per-student result dicts. Includes "wordpress_db" for
            students flagged "wordpress: true" in roster.yaml, unless
            dry_run.
        """
        roster = load_roster(roster_path)
        existing_usernames = set()
        results = []

        for _, entries in roster.items():
            for entry in entries or []:
                first_name, _, last_name = entry["name"].partition(" ")
                username = generate_username(first_name, last_name or first_name, existing_usernames)
                existing_usernames.add(username)
                wordpress = entry.get("wordpress", False)

                network = DockerNetwork(username, config=self._config)
                nginx = NginxConfig(username, config=self._config)
                result = {"username": username, "network": network.name, "wordpress": wordpress}
                if not dry_run:
                    network.create()
                    nginx.render_personal_blocks()
                    nginx.render_instruction_sheet(wordpress=wordpress)
                    if wordpress:
                        MySQLAccount(username, config=self._config).provision_wordpress()
                        nginx.render_wordpress_block()
                        nginx.render_wordpress_compose()
                        result["wordpress_db"] = f"{username}_wp"
                results.append(result)

        return results

    @staticmethod
    def _cross_reference_groups(roster_names, groups):
        """Cross-reference groups.yaml membership against a list of roster names.

        This class's own implementation of the membership cross-check
        (unassigned/unrecognized/multi-group) — not an import from
        procedural — built on `src.core.text_matching.fuzzy_match` for
        typo suggestions.

        Args:
            roster_names: Iterable of every student name in the roster.
            groups: Dict mapping group name to list of member names.

        Returns:
            Dict with "unassigned", "unrecognized", and "multi_group" keys.
        """
        roster_names = list(roster_names)
        roster_set = set(roster_names)

        membership_count = {}
        unrecognized = []

        for members in groups.values():
            for name in members:
                if name in roster_set:
                    membership_count[name] = membership_count.get(name, 0) + 1
                else:
                    suggestion = fuzzy_match(name, roster_names)
                    unrecognized.append((name, suggestion))

        assigned = set(membership_count)
        unassigned = [name for name in roster_names if name not in assigned]
        multi_group = [name for name, count in membership_count.items() if count > 1]

        return {
            "unassigned": unassigned,
            "unrecognized": unrecognized,
            "multi_group": multi_group,
        }

    def cross_reference(self, roster_path, groups_path):
        """Cross-reference groups.yaml membership against the roster.

        Args:
            roster_path: Path to roster.yaml.
            groups_path: Path to groups.yaml.

        Returns:
            Dict with "unassigned", "unrecognized", and "multi_group" keys.
        """
        roster = load_roster(roster_path)
        roster_names = [entry["name"] for entries in roster.values() for entry in entries or []]
        with open(groups_path) as f:
            groups = yaml.safe_load(f) or {}
        return self._cross_reference_groups(roster_names, groups)

    def provision_groups(self, groups_path, roster_path=None, dry_run=False):
        """Provision every project group listed in groups.yaml.

        Args:
            groups_path: Path to groups.yaml.
            roster_path: Optional path to roster.yaml, for cross-referencing.
            dry_run: If True, preview only.

        Returns:
            Dict with "results" (per-group result dicts) and, if a roster
            was supplied, "cross_reference".
        """
        with open(groups_path) as f:
            groups_data = yaml.safe_load(f) or {}

        self._groups = [
            Group(groupname, members, config=self._config)
            for groupname, members in groups_data.items()
        ]
        results = [group.provision(dry_run=dry_run) for group in self._groups]

        output = {"results": results}
        if roster_path:
            output["cross_reference"] = self.cross_reference(roster_path, groups_path)
        return output

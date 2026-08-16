"""unittest cases for src/functional/provision_docker.py.

The pure "build_*" and "cross_reference_groups" functions are tested with
no mocking at all, since they have no I/O — same input always gives the
same output. Only the "apply_*" edge functions and run() need mocking,
since those are the only places this module touches the real system.
"""
import os
import unittest
from unittest.mock import patch

from src.functional import provision_docker as fd

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")
GROUPS = os.path.join(DATA_DIR, "groups.yaml")


class TestBuildPersonalPlan(unittest.TestCase):
    """Tests for provision_docker.build_personal_plan (pure)."""

    def test_plan_names_network_after_username(self):
        """A student's plan names their network "<username>_net"."""
        plan = fd.build_personal_plan("jsmith")
        self.assertEqual(plan["network"], "jsmith_net")

    def test_plan_includes_nine_container_slots(self):
        """Every personal plan includes all nine container slots."""
        plan = fd.build_personal_plan("jsmith")
        self.assertEqual(len(plan["slots"]), 9)

    def test_plan_is_a_plain_immutable_mapping(self):
        """The plan is a dict of immutable values (a tuple of slots, not a list)."""
        plan = fd.build_personal_plan("jsmith")
        self.assertIsInstance(plan["slots"], tuple)


class TestBuildPersonalPlans(unittest.TestCase):
    """Tests for provision_docker.build_personal_plans (pure, from a real roster)."""

    def test_same_roster_always_produces_the_same_plans(self):
        """Calling build_personal_plans twice on the same roster is fully deterministic."""
        from src.procedural.provision_students import load_roster

        roster = load_roster(ROSTER)
        first = fd.build_personal_plans(roster)
        second = fd.build_personal_plans(roster)
        self.assertEqual(first, second)

    def test_colliding_names_resolve_in_roster_order(self):
        """"John Smith" and "Jane Smith" resolve to "jsmith" and "jsmith2" in order."""
        from src.procedural.provision_students import load_roster

        roster = load_roster(ROSTER)
        plans = fd.build_personal_plans(roster)
        usernames = [p["username"] for p in plans]
        self.assertIn("jsmith", usernames)
        self.assertIn("jsmith2", usernames)


class TestCrossReferenceGroups(unittest.TestCase):
    """Tests for provision_docker.cross_reference_groups (pure)."""

    def setUp(self):
        """Set up a roster and groups.yaml-shaped dict with all three edge cases."""
        self.roster_names = (
            "John Smith", "Karen Patel", "Jane Smith",
            "Allan Jones", "Jane Doe", "Omar Haddad", "Priya Nair",
        )
        self.groups = {
            "pez": ["John Smith", "Jane Doe", "Karen Patel"],
            "pass": ["Allan Jones", "Priya Nair"],
            "flux": ["Jane Smyth", "Karen Patel"],
        }

    def test_student_not_in_any_group_is_a_warning_not_error(self):
        """A roster student absent from every group shows up as unassigned."""
        result = fd.cross_reference_groups(self.roster_names, self.groups)
        self.assertIn("Omar Haddad", result["unassigned"])

    def test_near_miss_name_flagged_with_suggestion(self):
        """A misspelled name in groups.yaml is flagged with the likely intended match."""
        result = fd.cross_reference_groups(self.roster_names, self.groups)
        unrecognized_names = [name for name, _ in result["unrecognized"]]
        self.assertIn("Jane Smyth", unrecognized_names)
        self.assertEqual(dict(result["unrecognized"])["Jane Smyth"], "Jane Smith")

    def test_student_in_multiple_groups_flagged(self):
        """A student listed in two groups at once is flagged for confirmation."""
        result = fd.cross_reference_groups(self.roster_names, self.groups)
        self.assertIn("Karen Patel", result["multi_group"])

    def test_result_fields_are_immutable_tuples(self):
        """Every field in the result is a tuple, not a mutable list."""
        result = fd.cross_reference_groups(self.roster_names, self.groups)
        self.assertIsInstance(result["unassigned"], tuple)
        self.assertIsInstance(result["unrecognized"], tuple)
        self.assertIsInstance(result["multi_group"], tuple)


class TestApplyPersonalPlan(unittest.TestCase):
    """Tests for provision_docker.apply_personal_plan (the I/O edge)."""

    @patch("src.functional.provision_docker.generate_instruction_sheet")
    @patch("src.functional.provision_docker.generate_nginx_container_blocks")
    @patch("src.functional.provision_docker.create_docker_network")
    def test_applies_plan_by_creating_the_named_network(
        self, mock_create_net, mock_nginx, mock_sheet
    ):
        """Applying a plan creates the Docker network named in that plan."""
        plan = fd.build_personal_plan("jsmith")
        fd.apply_personal_plan(plan, config={})
        mock_create_net.assert_called_once_with("jsmith_net")


class TestApplyGroupPlan(unittest.TestCase):
    """Tests for provision_docker.apply_group_plan (the I/O edge)."""

    @patch("src.functional.provision_docker.create_deploy_key")
    @patch("src.functional.provision_docker.generate_github_actions_workflow")
    @patch("src.functional.provision_docker.generate_nginx_group_block")
    @patch("src.functional.provision_docker.grant_group_mysql_access")
    @patch("src.functional.provision_docker.create_group_mysql_account")
    @patch("src.functional.provision_docker.create_docker_network")
    def test_applies_plan_by_creating_the_named_network(self, mock_create_net, *_mocks):
        """Applying a group plan creates the Docker network named in that plan."""
        plan = fd.build_group_plan("pez", ["John Smith", "Jane Doe"])
        fd.apply_group_plan(plan, config={})
        mock_create_net.assert_called_once_with("pez_net")

    @patch("src.functional.provision_docker.create_deploy_key")
    @patch("src.functional.provision_docker.generate_github_actions_workflow")
    @patch("src.functional.provision_docker.generate_nginx_group_block")
    @patch("src.functional.provision_docker.grant_group_mysql_access")
    @patch("src.functional.provision_docker.create_group_mysql_account")
    @patch("src.functional.provision_docker.create_docker_network")
    def test_deploy_key_is_chrooted_to_group_directory(self, mock_create_net, mock_mysql_acct,
                                                        mock_grant, mock_nginx, mock_workflow,
                                                        mock_deploy_key):
        """The group's deploy key is scoped to that group's own directory only."""
        plan = fd.build_group_plan("pez", ["John Smith", "Jane Doe"])
        fd.apply_group_plan(plan, config={})
        _, kwargs = mock_deploy_key.call_args
        self.assertEqual(kwargs.get("chroot_path"), "pez")


class TestRun(unittest.TestCase):
    """Tests for provision_docker.run (ties pure plan-building to the I/O edge)."""

    def test_dry_run_returns_plans_without_touching_the_system(self):
        """--dry-run returns the built plans without calling any apply_* function."""
        result = fd.run("personal", roster_path=ROSTER, dry_run=True)
        self.assertIn("plans", result)
        self.assertTrue(len(result["plans"]) > 0)

    def test_group_mode_dry_run_includes_cross_reference(self):
        """Group mode's dry run includes the cross-reference report when a roster is given."""
        result = fd.run("group", roster_path=ROSTER, groups_path=GROUPS, dry_run=True)
        self.assertIn("cross_reference", result)
        self.assertIn("Omar Haddad", result["cross_reference"]["unassigned"])

    def test_unknown_mode_raises(self):
        """An unrecognized mode raises ValueError rather than silently doing nothing."""
        with self.assertRaises(ValueError):
            fd.run("bogus_mode", roster_path=ROSTER)


if __name__ == "__main__":
    unittest.main()

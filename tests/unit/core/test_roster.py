"""unittest cases for src/core/roster.py.

load_roster/load_teacher_roster are shared by all three paradigms — the
functional paradigm in particular has no `provision_students.py` of its
own to hang this logic off of, which is part of why it lives in
src/core rather than any one paradigm. See DECISIONS.md.
"""
import os
import unittest

from src.core.roster import VALID_ROSTER_KEYS, load_roster, load_teacher_roster

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")
ROSTER = os.path.join(DATA_DIR, "roster.yaml")
ROSTER_UNRECOGNIZED_GROUP = os.path.join(DATA_DIR, "roster_unrecognized_group.yaml")
ROSTER_DUPLICATE_EMAIL = os.path.join(DATA_DIR, "roster_duplicate_email.yaml")
TEACHER_ROSTER = os.path.join(DATA_DIR, "teacher_roster.yaml")
TEACHER_ROSTER_DUPLICATE_EMAIL = os.path.join(DATA_DIR, "teacher_roster_duplicate_email.yaml")


class TestLoadRoster(unittest.TestCase):
    """Tests for roster.load_roster."""

    def test_loads_all_four_group_keys(self):
        """A clean roster file exposes all four Unix group keys."""
        roster = load_roster(ROSTER)
        for key in VALID_ROSTER_KEYS:
            self.assertIn(key, roster)

    def test_wordpress_flag_defaults_false_and_honours_opt_in(self):
        """The per-entry "wordpress" flag defaults to False and is preserved when set."""
        roster = load_roster(ROSTER)
        karen = next(e for e in roster["yr1-bits"] if e["name"] == "Karen Patel")
        john = next(e for e in roster["yr1-bits"] if e["name"] == "John Smith")
        self.assertTrue(karen["wordpress"])
        self.assertFalse(john["wordpress"])

    def test_unrecognized_group_key_is_rejected(self):
        """A group key outside VALID_ROSTER_KEYS (e.g. "yr3-bits") is rejected."""
        with self.assertRaises(ValueError) as ctx:
            load_roster(ROSTER_UNRECOGNIZED_GROUP)
        self.assertIn("yr3-bits", str(ctx.exception))

    def test_duplicate_email_across_two_names_is_rejected(self):
        """The same email address used by two different roster entries is rejected."""
        with self.assertRaises(ValueError) as ctx:
            load_roster(ROSTER_DUPLICATE_EMAIL)
        self.assertIn("dupe@student.ca", str(ctx.exception))


class TestLoadTeacherRoster(unittest.TestCase):
    """Tests for roster.load_teacher_roster."""

    def test_loads_every_teacher_entry(self):
        """A clean teacher roster file returns every listed teacher."""
        teachers = load_teacher_roster(TEACHER_ROSTER)
        names = {t["name"] for t in teachers}
        self.assertIn("Pat Reynolds", names)
        self.assertIn("Morgan Lee", names)

    def test_duplicate_email_across_two_teachers_is_rejected(self):
        """The same email address used by two different teacher entries is rejected."""
        with self.assertRaises(ValueError) as ctx:
            load_teacher_roster(TEACHER_ROSTER_DUPLICATE_EMAIL)
        self.assertIn("dupe@itas.ca", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

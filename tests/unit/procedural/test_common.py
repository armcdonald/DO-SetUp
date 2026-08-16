"""unittest cases for src/procedural/common.py.

Covers the helpers shared by every procedural provisioning/deprovisioning
script: username generation, SSH key validation, fuzzy name matching, and
config loading. See tests/README.md for how this fits into the overall
test strategy.
"""
import os
import unittest

from src.procedural import common

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")


class TestGenerateUsername(unittest.TestCase):
    """Tests for common.generate_username."""

    def test_basic_first_initial_last_name(self):
        """A single student with no collisions gets first-initial + last-name."""
        self.assertEqual(
            common.generate_username("John", "Smith", existing_usernames=set()),
            "jsmith",
        )

    def test_collision_appends_incrementing_number(self):
        """A username that's already taken gets a "2" suffix."""
        existing = {"jsmith"}
        self.assertEqual(
            common.generate_username("Jane", "Smith", existing_usernames=existing),
            "jsmith2",
        )

    def test_double_collision_increments_again(self):
        """A third student sharing the same base username gets suffix "3"."""
        existing = {"jsmith", "jsmith2"}
        self.assertEqual(
            common.generate_username("James", "Smith", existing_usernames=existing),
            "jsmith3",
        )

    def test_username_is_lowercase_regardless_of_input_case(self):
        """Mixed-case input names always produce a lowercase username."""
        self.assertEqual(
            common.generate_username("KAREN", "Patel", existing_usernames=set()),
            "kpatel",
        )


class TestValidateSshPublicKey(unittest.TestCase):
    """Tests for common.validate_ssh_public_key."""

    def _read(self, filename):
        """Read a fixture key file from tests/data/ssh_keys/."""
        with open(os.path.join(DATA_DIR, "ssh_keys", filename)) as f:
            return f.read()

    def test_valid_ed25519_key_accepted(self):
        """A real ed25519 public key passes validation without raising."""
        key = self._read("valid_ed25519.pub")
        common.validate_ssh_public_key(key)

    def test_valid_rsa_key_accepted(self):
        """A real RSA public key passes validation without raising."""
        key = self._read("valid_rsa.pub")
        common.validate_ssh_public_key(key)

    def test_private_key_submission_rejected(self):
        """Submitting a private key by mistake is rejected with ValueError."""
        key = self._read("invalid_private_key_submitted.txt")
        with self.assertRaises(ValueError):
            common.validate_ssh_public_key(key)

    def test_unsupported_key_type_rejected(self):
        """An ECDSA key is rejected since only ed25519/RSA are supported."""
        key = self._read("unsupported_ecdsa.pub")
        with self.assertRaises(ValueError):
            common.validate_ssh_public_key(key)

    def test_garbage_input_rejected(self):
        """Non-key text pasted by mistake is rejected with ValueError."""
        key = self._read("invalid_garbage.txt")
        with self.assertRaises(ValueError):
            common.validate_ssh_public_key(key)


class TestFuzzyMatch(unittest.TestCase):
    """Tests for common.fuzzy_match."""

    def setUp(self):
        """Set up a small pool of known-good candidate names."""
        self.candidates = ["John Smith", "Jane Doe", "Karen Patel", "Allan Jones"]

    def test_exact_match_returns_itself(self):
        """A name that's already an exact match returns itself."""
        self.assertEqual(common.fuzzy_match("Jane Doe", self.candidates), "Jane Doe")

    def test_near_miss_typo_suggests_closest_match(self):
        """A one-character typo ("Jane Smyth") resolves to the intended name."""
        # "Jane Smyth" is a near-miss of "Jane Smith" from groups.yaml's fuzzy-match scenario
        self.assertEqual(
            common.fuzzy_match("Jane Smyth", self.candidates + ["Jane Smith"]),
            "Jane Smith",
        )

    def test_no_reasonable_match_returns_none(self):
        """A name unrelated to any candidate returns None rather than a bad guess."""
        self.assertIsNone(common.fuzzy_match("Zzyzx Qwerty", self.candidates))


class TestLoadConfig(unittest.TestCase):
    """Tests for common.load_config."""

    def test_loads_defaults_from_config_file(self):
        """Values present in the config file are read into the merged config."""
        config = common.load_config(os.path.join(DATA_DIR, "config.yaml"))
        self.assertEqual(config["domain"], "appdev.itas.ca")
        self.assertEqual(config["mysql_port"], 3306)

    def test_cli_override_takes_precedence_over_config_file(self):
        """An explicit CLI override wins over the same key in the config file."""
        config = common.load_config(
            os.path.join(DATA_DIR, "config.yaml"),
            cli_overrides={"domain": "override.itas.ca"},
        )
        self.assertEqual(config["domain"], "override.itas.ca")

    def test_missing_config_file_falls_back_to_builtin_defaults(self):
        """With no config file and no overrides, built-in defaults are used."""
        config = common.load_config(config_path=None, cli_overrides=None)
        self.assertIn("domain", config)
        self.assertIn("archive_retention_years", config)


if __name__ == "__main__":
    unittest.main()

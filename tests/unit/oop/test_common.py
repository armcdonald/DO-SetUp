"""unittest cases for the OOP utility classes in src/oop/classes/.

Covers UsernameGenerator, SshKeyValidator, FuzzyMatcher, and ConfigLoader —
the OOP equivalents of src/procedural/common.py's free functions, which
these classes delegate to internally.
"""
import os
import unittest

from src.oop.classes import ConfigLoader, FuzzyMatcher, SshKeyValidator, UsernameGenerator

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")


class TestUsernameGenerator(unittest.TestCase):
    """Tests for the UsernameGenerator class."""

    def test_basic_first_initial_last_name(self):
        """A single student with no collisions gets first-initial + last-name."""
        generator = UsernameGenerator()
        self.assertEqual(generator.generate("John", "Smith"), "jsmith")

    def test_generator_remembers_usernames_it_has_issued(self):
        """A second call for a colliding name is disambiguated automatically,
        without the caller having to track existing usernames itself."""
        generator = UsernameGenerator()
        first = generator.generate("John", "Smith")
        second = generator.generate("Jane", "Smith")
        self.assertEqual(first, "jsmith")
        self.assertEqual(second, "jsmith2")

    def test_issued_usernames_property_reflects_history(self):
        """The issued_usernames property exposes everything generated so far."""
        generator = UsernameGenerator()
        generator.generate("John", "Smith")
        generator.generate("Karen", "Patel")
        self.assertEqual(generator.issued_usernames, frozenset({"jsmith", "kpatel"}))


class TestSshKeyValidator(unittest.TestCase):
    """Tests for the SshKeyValidator class."""

    def _read(self, filename):
        """Read a fixture key file from tests/data/ssh_keys/."""
        with open(os.path.join(DATA_DIR, "ssh_keys", filename)) as f:
            return f.read()

    def test_valid_ed25519_key_is_accepted(self):
        """A real ed25519 public key validates successfully and clears last_error."""
        validator = SshKeyValidator()
        self.assertTrue(validator.validate(self._read("valid_ed25519.pub")))
        self.assertIsNone(validator.last_error)

    def test_invalid_key_raises_and_records_last_error(self):
        """An invalid key raises ValueError and the same error is retrievable afterward."""
        validator = SshKeyValidator()
        with self.assertRaises(ValueError):
            validator.validate(self._read("invalid_private_key_submitted.txt"))
        self.assertIsInstance(validator.last_error, ValueError)


class TestFuzzyMatcher(unittest.TestCase):
    """Tests for the FuzzyMatcher class."""

    def test_default_threshold_matches_near_miss_typo(self):
        """The default threshold (0.8) still catches a one-character typo."""
        matcher = FuzzyMatcher()
        candidates = ["Jane Smith", "John Smith"]
        self.assertEqual(matcher.match("Jane Smyth", candidates), "Jane Smith")

    def test_strict_threshold_rejects_the_same_near_miss(self):
        """A stricter threshold can reject a match the default threshold would accept."""
        matcher = FuzzyMatcher(threshold=0.99)
        candidates = ["Jane Smith", "John Smith"]
        self.assertIsNone(matcher.match("Jane Smyth", candidates))

    def test_threshold_property_reflects_constructor_argument(self):
        """The configured threshold is readable back from the instance."""
        matcher = FuzzyMatcher(threshold=0.5)
        self.assertEqual(matcher.threshold, 0.5)


class TestConfigLoader(unittest.TestCase):
    """Tests for the ConfigLoader class."""

    def test_load_reads_config_file(self):
        """load() returns the merged config including values from the file."""
        loader = ConfigLoader(os.path.join(DATA_DIR, "config.yaml"))
        config = loader.load()
        self.assertEqual(config["domain"], "appdev.itas.ca")

    def test_load_is_cached_across_calls(self):
        """Calling load() twice returns the exact same cached dict object."""
        loader = ConfigLoader(os.path.join(DATA_DIR, "config.yaml"))
        first = loader.load()
        second = loader.load()
        self.assertIs(first, second)

    def test_reload_bypasses_the_cache(self):
        """reload() always re-reads the config file instead of using the cache."""
        loader = ConfigLoader(os.path.join(DATA_DIR, "config.yaml"))
        first = loader.load()
        second = loader.reload()
        self.assertEqual(first, second)
        self.assertIsNot(first, second)


if __name__ == "__main__":
    unittest.main()

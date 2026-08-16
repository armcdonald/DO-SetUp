"""unittest cases for src/core/config_schema.py.

ConfigModel and RosterEntryModel are deliberately strict (`extra="forbid"`)
so a typo'd config key or an unexpected roster field fails loudly at load
time instead of silently falling back to a default. pydantic's
ValidationError subclasses ValueError, so callers catching ValueError
(as every script in this project does) still catch these.
"""
import unittest

from pydantic import ValidationError

from src.core.config_schema import BUILTIN_DEFAULTS, ConfigModel, RosterEntryModel


class TestConfigModel(unittest.TestCase):
    """Tests for ConfigModel."""

    def test_defaults_construct_without_arguments(self):
        """ConfigModel() with no arguments succeeds and matches BUILTIN_DEFAULTS."""
        self.assertEqual(ConfigModel().model_dump(), BUILTIN_DEFAULTS)

    def test_known_field_override_is_accepted(self):
        """Overriding a real field (e.g. domain) is accepted."""
        config = ConfigModel(domain="test.itas.ca")
        self.assertEqual(config.domain, "test.itas.ca")

    def test_unknown_field_is_rejected(self):
        """A typo'd config key (e.g. "mysql_hots") is rejected, not silently ignored."""
        with self.assertRaises(ValidationError):
            ConfigModel(mysql_hots="127.0.0.1")

    def test_validation_error_is_a_value_error(self):
        """pydantic's ValidationError subclasses ValueError, so existing `except ValueError`
        handling throughout this project still catches config/roster validation failures."""
        self.assertTrue(issubclass(ValidationError, ValueError))

    def test_wrong_type_for_known_field_is_rejected(self):
        """A field given a value of the wrong type (e.g. a string port) is rejected."""
        with self.assertRaises(ValidationError):
            ConfigModel(mysql_port="not-a-number")


class TestRosterEntryModel(unittest.TestCase):
    """Tests for RosterEntryModel."""

    def test_valid_entry_is_accepted(self):
        """A well-formed entry with name and email is accepted."""
        entry = RosterEntryModel(name="John Smith", email="jsmith@student.ca")
        self.assertEqual(entry.name, "John Smith")

    def test_ssh_public_key_is_optional(self):
        """An entry with no ssh_public_key defaults to None rather than erroring."""
        entry = RosterEntryModel(name="John Smith", email="jsmith@student.ca")
        self.assertIsNone(entry.ssh_public_key)

    def test_malformed_email_is_rejected(self):
        """An email address that isn't actually an email address is rejected."""
        with self.assertRaises(ValidationError):
            RosterEntryModel(name="John Smith", email="not-an-email")

    def test_missing_email_is_rejected(self):
        """An entry missing the required email field is rejected."""
        with self.assertRaises(ValidationError):
            RosterEntryModel(name="John Smith")

    def test_unexpected_field_is_rejected(self):
        """An entry with an extra, unrecognized field is rejected, not silently ignored."""
        with self.assertRaises(ValidationError):
            RosterEntryModel(name="John Smith", email="jsmith@student.ca", phone="555-1234")


if __name__ == "__main__":
    unittest.main()

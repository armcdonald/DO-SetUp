"""unittest cases for src/core/identifiers.py.

`assert_safe_identifier` is the one gate every database/user/group name
passes through before it's spliced into SQL text or a Docker network
name — see DECISIONS.md, "Why library calls instead of shelling out".
"""
import unittest

from src.core.identifiers import assert_safe_identifier


class TestAssertSafeIdentifier(unittest.TestCase):
    """Tests for identifiers.assert_safe_identifier."""

    def test_plain_lowercase_name_is_accepted(self):
        """A plain username-shaped identifier passes without raising."""
        assert_safe_identifier("jsmith")

    def test_name_with_underscore_and_digits_is_accepted(self):
        """Underscores and digits after the first character are fine."""
        assert_safe_identifier("group_2_pez")

    def test_empty_string_is_rejected(self):
        """An empty identifier is never safe."""
        with self.assertRaises(ValueError):
            assert_safe_identifier("")

    def test_leading_digit_is_rejected(self):
        """An identifier can't start with a digit (SQL identifier rule)."""
        with self.assertRaises(ValueError):
            assert_safe_identifier("2pez")

    def test_backtick_is_rejected(self):
        """A stray backtick — the exact injection vector this check exists for — is rejected."""
        with self.assertRaises(ValueError):
            assert_safe_identifier("pez`; DROP TABLE users; --")

    def test_space_is_rejected(self):
        """Group names in groups.yaml are free text; a space must be rejected here."""
        with self.assertRaises(ValueError):
            assert_safe_identifier("my group")

    def test_error_message_includes_the_given_label(self):
        """The raised error names what kind of identifier failed, for a clearer message."""
        with self.assertRaises(ValueError) as ctx:
            assert_safe_identifier("bad name", label="group name")
        self.assertIn("group name", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()

"""Defines SshKeyValidator, the OOP wrapper around SSH public key validation."""
from src.core.ssh_keys import validate_ssh_public_key


class SshKeyValidator:
    """Validates SSH public keys submitted by students and teachers.

    Wraps the procedural `validate_ssh_public_key` check (rejects private
    keys and anything that isn't ed25519/RSA) and additionally remembers
    the last error it raised, so callers can inspect why a key failed
    without having to catch the exception themselves.
    """

    def __init__(self):
        """Initialize with no recorded validation failure yet."""
        self._last_error = None

    def validate(self, key_text):
        """Validate a submitted SSH public key.

        Args:
            key_text: The raw text the student/teacher submitted.

        Returns:
            True if the key is valid.

        Raises:
            ValueError: If the key is invalid; the same error is also
                stashed in `last_error` for later inspection.
        """
        try:
            validate_ssh_public_key(key_text)
        except ValueError as exc:
            self._last_error = exc
            raise
        self._last_error = None
        return True

    @property
    def last_error(self):
        """Return the last ValueError raised by validate(), or None."""
        return self._last_error

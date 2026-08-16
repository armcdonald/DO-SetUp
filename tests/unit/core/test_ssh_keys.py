"""unittest cases for src/core/ssh_keys.py.

`validate_ssh_public_key` parses the key structurally with `cryptography`
rather than doing a shallow base64-decode check — `invalid_corrupted_body`
exists specifically to prove that difference: it's valid base64 (so a
naive check would accept it) but not a structurally valid ed25519 key.
See DECISIONS.md, "Why library calls instead of shelling out".
"""
import os
import unittest

from src.core.ssh_keys import validate_ssh_public_key

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "data")


def _read(filename):
    """Read a fixture key file from tests/data/ssh_keys/."""
    with open(os.path.join(DATA_DIR, "ssh_keys", filename)) as f:
        return f.read()


class TestValidateSshPublicKey(unittest.TestCase):
    """Tests for ssh_keys.validate_ssh_public_key."""

    def test_valid_ed25519_key_accepted(self):
        """A real ed25519 public key passes validation without raising."""
        validate_ssh_public_key(_read("valid_ed25519.pub"))

    def test_valid_rsa_key_accepted(self):
        """A real RSA public key passes validation without raising."""
        validate_ssh_public_key(_read("valid_rsa.pub"))

    def test_private_key_submission_rejected(self):
        """Submitting a private key by mistake is rejected with ValueError."""
        with self.assertRaises(ValueError):
            validate_ssh_public_key(_read("invalid_private_key_submitted.txt"))

    def test_unsupported_key_type_rejected(self):
        """An ECDSA key is rejected since only ed25519/RSA are supported.

        cryptography's load_ssh_public_key() alone parses ECDSA keys
        successfully (it only checks structural validity, not algorithm
        policy) — this test also confirms the algorithm allow-list check
        on top of that parse is actually wired in, not just the parse.
        """
        with self.assertRaises(ValueError):
            validate_ssh_public_key(_read("unsupported_ecdsa.pub"))

    def test_garbage_input_rejected(self):
        """Non-key text pasted by mistake is rejected with ValueError."""
        with self.assertRaises(ValueError):
            validate_ssh_public_key(_read("invalid_garbage.txt"))

    def test_structurally_corrupted_body_rejected_despite_valid_base64(self):
        """A key with a corrupted-but-still-base64 body is rejected.

        This is the case a naive "is it valid base64" check would have
        wrongly accepted — validate_ssh_public_key actually parses the
        key with cryptography's load_ssh_public_key(), which fails on
        this fixture even though the text is superficially well-formed.
        """
        with self.assertRaises(ValueError):
            validate_ssh_public_key(_read("invalid_corrupted_body.pub"))


if __name__ == "__main__":
    unittest.main()

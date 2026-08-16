"""The one place that decides whether a submitted SSH public key is acceptable.

Rejects private key submissions, anything that isn't `ssh-ed25519` or
`ssh-rsa` by type prefix, and — using `cryptography`'s SSH key parser —
anything that isn't a *structurally valid* key of that type. See
DECISIONS.md for why this is core rather than duplicated per paradigm:
there's one policy ("which key types, validated how"), not three.
"""
from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey
from cryptography.hazmat.primitives.serialization import load_ssh_public_key

#: SSH key types accepted from student/teacher submissions, per DESIGN.md.
ALLOWED_SSH_KEY_TYPES = ("ssh-ed25519", "ssh-rsa")

#: cryptography classes corresponding to ALLOWED_SSH_KEY_TYPES.
_ALLOWED_SSH_KEY_CLASSES = (Ed25519PublicKey, RSAPublicKey)


def validate_ssh_public_key(key_text):
    """Validate a submitted SSH public key, rejecting anything unsafe or unsupported.

    Args:
        key_text: The raw text the student/teacher submitted.

    Raises:
        ValueError: If the submission is a private key, an unsupported key
            type, or not a structurally valid public key of an allowed type.
    """
    text = key_text.strip()

    if "PRIVATE KEY" in text:
        raise ValueError(
            "This looks like a private key. Submit only your public key "
            "(the file usually ending in .pub)."
        )

    parts = text.split()
    if len(parts) < 2 or parts[0] not in ALLOWED_SSH_KEY_TYPES:
        raise ValueError(
            f"Unsupported or unrecognized SSH key type. Only "
            f"{' and '.join(ALLOWED_SSH_KEY_TYPES)} keys are accepted."
        )

    try:
        key = load_ssh_public_key(text.encode())
    except (ValueError, UnsupportedAlgorithm) as exc:
        raise ValueError(
            "SSH key body could not be parsed as a valid public key."
        ) from exc

    if not isinstance(key, _ALLOWED_SSH_KEY_CLASSES):
        raise ValueError(f"Unsupported SSH key algorithm: {type(key).__name__}.")

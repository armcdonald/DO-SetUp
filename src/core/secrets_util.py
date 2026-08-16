"""The one random-password generator, shared by all three paradigms.

Named `secrets_util` rather than `secrets` so it doesn't shadow the
standard library module it wraps.
"""
import secrets
import string


def generate_password(length=20):
    """Generate a random password for a new MySQL or shell account.

    Args:
        length: Number of characters in the generated password.

    Returns:
        A random string drawn from letters, digits, and a small set of
        punctuation, suitable for emailing to a student or teacher.
    """
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*"
    return "".join(secrets.choice(alphabet) for _ in range(length))

"""The one place that decides whether a string is safe to use as a MySQL/Docker identifier.

Every paradigm's MySQL and Docker plumbing calls this before splicing a
username or group name into SQL or a Docker command, since identifiers
can't be parameterized the way values can. It lives in `src.core` rather
than any one paradigm because there's exactly one correct answer to "is
this string safe here" — three independently-maintained copies of this
rule would be a security liability, not a teaching opportunity. See
DECISIONS.md.
"""
import re

#: Starts with a letter, then letters/digits/underscores only. Deliberately
#: stricter than DESIGN.md's "arbitrary strings" description of group
#: names — that's fine for display, not for something handed to MySQL or
#: Docker.
_IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def assert_safe_identifier(name, label="identifier"):
    """Validate that a string is safe to use as a MySQL/Docker identifier.

    Args:
        name: The string to validate.
        label: What to call it in the error message (e.g. "group name").

    Returns:
        `name` unchanged, for convenient use in an expression.

    Raises:
        ValueError: If `name` is empty or contains anything other than
            ASCII letters, digits, and underscores (and doesn't start with
            a letter).
    """
    if not name or not _IDENTIFIER_PATTERN.match(name):
        raise ValueError(
            f"{label} {name!r} isn't safe to use as a MySQL/Docker identifier. "
            f"Use only letters, digits, and underscores, starting with a letter."
        )
    return name

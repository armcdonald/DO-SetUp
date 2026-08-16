"""The one username-generation algorithm, shared by all three paradigms.

First-initial + last-name, with incrementing numeric suffixes on
collision. Deterministic and order-dependent (whoever's processed first
gets the bare name), so it has to be the same algorithm everywhere for
the three paradigms to produce identical results on the same roster, per
DESIGN.md.
"""
import re


def generate_username(first_name, last_name, existing_usernames):
    """Generate a username as first-initial + last-name, disambiguating collisions.

    Args:
        first_name: The person's first name (any case).
        last_name: The person's last name (any case, spaces/punctuation stripped).
        existing_usernames: Set of usernames already in use; the result is
            guaranteed not to collide with any of them.

    Returns:
        A lowercase username, e.g. "jsmith", or "jsmith2" if "jsmith" is
        already taken, "jsmith3" if both "jsmith" and "jsmith2" are taken,
        and so on.
    """
    base = re.sub(r"[^a-z0-9]", "", (first_name[0] + last_name).lower())
    username = base
    suffix = 2
    while username in existing_usernames:
        username = f"{base}{suffix}"
        suffix += 1
    return username

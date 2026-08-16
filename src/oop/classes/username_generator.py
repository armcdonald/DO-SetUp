"""Defines UsernameGenerator, the OOP wrapper around username generation."""
from src.core.naming import generate_username


class UsernameGenerator:
    """Generates collision-free usernames for students and teachers.

    Wraps the procedural `generate_username` helper (first-initial +
    last-name, with incrementing numeric suffixes on collision) behind an
    object that remembers which usernames it has already handed out
    during a single provisioning run.
    """

    def __init__(self):
        """Initialize an empty set of usernames issued so far by this instance."""
        self._issued_usernames = set()

    def generate(self, first_name, last_name, existing_usernames=None):
        """Generate the next available username for a person.

        Args:
            first_name: The person's first name.
            last_name: The person's last name.
            existing_usernames: Optional extra set of usernames to avoid,
                on top of any this generator has already issued (useful
                for merging in usernames already on the live system).

        Returns:
            A new, collision-free username, which is also recorded
            internally so subsequent calls won't repeat it.
        """
        combined = self._issued_usernames | set(existing_usernames or [])
        username = generate_username(first_name, last_name, combined)
        self._issued_usernames.add(username)
        return username

    @property
    def issued_usernames(self):
        """Return the set of usernames issued so far (read-only view)."""
        return frozenset(self._issued_usernames)

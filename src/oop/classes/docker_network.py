"""Defines DockerNetwork, the OOP representation of an isolated Docker network."""
from src.core.docker_engine import create_network, remove_network


class DockerNetwork:
    """An isolated Docker network belonging to one student or project group.

    Knows how to create and remove itself; per-student and per-group
    networks are both represented by this same class since they behave
    identically at the Docker level (only the naming convention differs).
    Built directly on `src.core.docker_engine` — the one shared docker-py
    connection layer — rather than on procedural's scripts, so this class
    has no dependency on another paradigm.
    """

    def __init__(self, owner_name, config=None):
        """Initialize a Docker network for a given owner.

        Args:
            owner_name: The username or group name this network belongs to.
            config: Merged config dict (unused by docker_engine directly,
                kept for a consistent constructor shape with other classes).
        """
        self._owner_name = owner_name
        self._config = config
        self._name = f"{owner_name}_net"
        self._created = False

    @property
    def name(self):
        """Return the Docker network's name (e.g. "jsmith_net", "pez_net")."""
        return self._name

    def create(self):
        """Create this Docker network (idempotent - already-exists is not an error)."""
        create_network(self._name)
        self._created = True

    def remove(self):
        """Remove this Docker network (idempotent - not-found is not an error)."""
        remove_network(self._name)
        self._created = False

    @property
    def is_created(self):
        """Return True if create() has been called on this instance."""
        return self._created

"""The one docker-py connection layer, shared by all three paradigms.

Raw network create/remove against the local Docker daemon. Idempotency is
implemented by checking `networks.list(names=[name])` first rather than
relying on exception handling for "already exists," since that behavior
isn't consistent across Docker Engine/docker-py versions.
"""
import re

import docker

_client = None

#: Network names in this codebase are always "{username_or_groupname}_net" —
#: the same strict pattern as core.identifiers, since there's no reason to
#: allow Docker's broader legal charset here.
_NETWORK_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _assert_safe_network_name(name):
    """Validate that a Docker network name is safe to pass to the daemon.

    Args:
        name: The network name to validate.

    Raises:
        ValueError: If `name` is empty or contains anything other than
            ASCII letters, digits, and underscores.
    """
    if not name or not _NETWORK_NAME_PATTERN.match(name):
        raise ValueError(
            f"Docker network name {name!r} isn't safe — use only letters, "
            f"digits, and underscores, starting with a letter."
        )


def get_client():
    """Return a cached docker-py client connected to the local Docker daemon.

    Returns:
        A docker.DockerClient instance (connected via the environment,
        i.e. the local Unix socket on the droplet).
    """
    global _client
    if _client is None:
        _client = docker.from_env()
    return _client


def create_network(name):
    """Create a Docker network, doing nothing if one with this name already exists.

    Args:
        name: The Docker network name to create.

    Raises:
        ValueError: If `name` isn't a safe identifier.
    """
    _assert_safe_network_name(name)
    client = get_client()
    if not client.networks.list(names=[name]):
        client.networks.create(name, driver="bridge")


def remove_network(name):
    """Remove a Docker network, doing nothing if none with this name exists.

    Args:
        name: The Docker network name to remove.

    Raises:
        ValueError: If `name` isn't a safe identifier.
    """
    _assert_safe_network_name(name)
    client = get_client()
    for network in client.networks.list(names=[name]):
        network.remove()

"""Procedural-style facade over src/core's docker-py connection layer.

`get_client`, `create_network`, and `remove_network` are straight
re-exports of `src.core.docker_engine` — network create/remove has
exactly one correct behavior (idempotent, name-validated), so there's
nothing paradigm-specific to add on top. This module exists so
procedural scripts keep importing from `src.procedural.docker_client`
by name.
"""
from src.core.docker_engine import create_network, get_client, remove_network

__all__ = ["create_network", "get_client", "remove_network"]

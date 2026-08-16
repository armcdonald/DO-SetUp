"""Functional-style facade over src/core — free functions, no classes.

Same idea as `src.procedural.common`: a thin, paradigm-flavored wrapper
around the paradigm-neutral implementations in `src/core`, so the
functional paradigm has no dependency on procedural. Since `src/core`'s
functions are already plain, side-effect-minimal free functions, this
facade is close to a straight re-export — the functional "flavor" here
is mainly that `build_*`/`cross_reference_groups` in
`provision_docker.py` treat these as pure building blocks composed
with `map`/`filter`/`reduce`.
"""
from src.core.config_loading import load_config
from src.core.naming import generate_username
from src.core.text_matching import fuzzy_match

__all__ = ["fuzzy_match", "generate_username", "load_config"]

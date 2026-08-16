"""The one config-merging function, shared by all three paradigms.

Layers BUILTIN_DEFAULTS, then config.yaml, then CLI overrides, and
validates the result against ConfigModel — see config_schema.py.
"""
import yaml

from src.core.config_schema import BUILTIN_DEFAULTS, ConfigModel


def load_config(config_path=None, cli_overrides=None):
    """Load configuration, layering config file values and CLI overrides over defaults.

    Precedence, lowest to highest: BUILTIN_DEFAULTS, then the config file
    (if given), then `cli_overrides` (if given). The merged result is
    validated against ConfigModel, so an unknown key (typo) or a
    wrong-typed value raises a clear error immediately.

    Args:
        config_path: Path to a YAML config file, or None to skip it.
        cli_overrides: Mapping of explicitly-passed CLI flag values; keys
            with a value of None are treated as "not passed" and ignored.

    Returns:
        The merged, validated configuration dict.

    Raises:
        ValidationError: If the merged config doesn't match ConfigModel
            (unknown key or wrong type). Subclasses ValueError.
    """
    merged = dict(BUILTIN_DEFAULTS)

    if config_path:
        with open(config_path) as f:
            file_config = yaml.safe_load(f) or {}
        merged.update(file_config)

    if cli_overrides:
        merged.update({k: v for k, v in cli_overrides.items() if v is not None})

    return ConfigModel(**merged).model_dump()

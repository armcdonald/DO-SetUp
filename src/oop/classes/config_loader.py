"""Defines ConfigLoader, the OOP wrapper around config.yaml loading."""
from src.core.config_loading import load_config


class ConfigLoader:
    """Loads and caches the merged configuration for a provisioning run.

    Wraps the procedural `load_config` helper (built-in defaults, then
    config.yaml, then CLI overrides) and caches the result so repeated
    reads within the same run don't re-parse the file.
    """

    def __init__(self, config_path=None, cli_overrides=None):
        """Store the config path and CLI overrides without loading yet.

        Args:
            config_path: Path to a YAML config file, or None to skip it.
            cli_overrides: Mapping of explicitly-passed CLI flag values.
        """
        self._config_path = config_path
        self._cli_overrides = cli_overrides
        self._cached_config = None

    def load(self):
        """Load the configuration, caching the result for subsequent calls.

        Returns:
            The merged configuration dict.
        """
        if self._cached_config is None:
            self._cached_config = load_config(self._config_path, self._cli_overrides)
        return self._cached_config

    def reload(self):
        """Force a fresh reload of the configuration, bypassing the cache.

        Returns:
            The freshly merged configuration dict.
        """
        self._cached_config = load_config(self._config_path, self._cli_overrides)
        return self._cached_config

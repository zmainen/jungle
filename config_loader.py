"""Configuration loader for Jungle Viewer

Loads and validates YAML configuration with environment variable substitution.
"""
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional
import yaml


class ConfigLoader:
    """Load and manage YAML configuration with environment variable substitution."""

    def __init__(self, config_path: Optional[str] = None):
        """Initialize configuration loader.

        Args:
            config_path: Path to config.yaml. If None, looks in current directory.
        """
        if config_path is None:
            config_path = Path(__file__).parent / "config.yaml"
        else:
            config_path = Path(config_path)

        if not config_path.exists():
            raise FileNotFoundError(f"Configuration file not found: {config_path}")

        self.config_path = config_path
        self._config = None
        self._load()

    def _load(self):
        """Load and parse YAML configuration."""
        with open(self.config_path, 'r') as f:
            raw_config = yaml.safe_load(f)

        # Perform environment variable substitution
        self._config = self._substitute_env_vars(raw_config)

        # Expand home directory paths
        self._expand_paths()

        # Validate configuration
        self._validate()

    def _substitute_env_vars(self, obj: Any) -> Any:
        """Recursively substitute environment variables in config values.

        Supports ${VAR_NAME} and ${VAR_NAME:-default} syntax.

        Args:
            obj: Configuration object (dict, list, or primitive)

        Returns:
            Object with environment variables substituted
        """
        if isinstance(obj, dict):
            return {k: self._substitute_env_vars(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [self._substitute_env_vars(item) for item in obj]
        elif isinstance(obj, str):
            return self._substitute_string(obj)
        else:
            return obj

    def _substitute_string(self, value: str) -> str:
        """Substitute environment variables in a string.

        Args:
            value: String that may contain ${VAR} or ${VAR:-default}

        Returns:
            String with substituted values
        """
        # Pattern matches ${VAR} or ${VAR:-default}
        pattern = r'\$\{([^}:]+)(?::(-[^}]+))?\}'

        def replace(match):
            var_name = match.group(1)
            default = match.group(2)[1:] if match.group(2) else None
            return os.environ.get(var_name, default or '')

        return re.sub(pattern, replace, value)

    def _expand_paths(self):
        """Expand ~ in path values."""
        def expand_path(obj: Any) -> Any:
            if isinstance(obj, dict):
                return {k: expand_path(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [expand_path(item) for item in obj]
            elif isinstance(obj, str) and ('/' in obj or '\\' in obj):
                # Looks like a path
                expanded = os.path.expanduser(obj)
                return expanded
            else:
                return obj

        self._config = expand_path(self._config)

    def _validate(self):
        """Validate configuration structure and required fields."""
        required_sections = ['sources', 'storage', 'openai', 'analysis']

        for section in required_sections:
            if section not in self._config:
                raise ValueError(f"Missing required configuration section: {section}")

        # Validate storage paths
        storage = self._config['storage']
        if not storage.get('data_dir'):
            raise ValueError("storage.data_dir is required")

        # Validate at least one source is configured
        sources = self._config['sources']
        if not any(sources.values()):
            # Check if any source exists
            if not any(key in sources for key in ['chatgpt', 'google_drive', 'bear']):
                raise ValueError("At least one data source must be configured")

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get configuration value using dot notation.

        Args:
            key_path: Dot-separated path (e.g., 'sources.chatgpt.enabled')
            default: Default value if key not found

        Returns:
            Configuration value

        Example:
            config.get('openai.api_key')
            config.get('sources.chatgpt.input_path')
        """
        keys = key_path.split('.')
        value = self._config

        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return default

        return value

    def get_source_config(self, source_name: str) -> Dict[str, Any]:
        """Get configuration for a specific data source.

        Args:
            source_name: Name of source ('chatgpt', 'google_drive', 'bear')

        Returns:
            Source configuration dictionary
        """
        return self.get(f'sources.{source_name}', {})

    def is_source_enabled(self, source_name: str) -> bool:
        """Check if a data source is enabled.

        Args:
            source_name: Name of source

        Returns:
            True if source is enabled
        """
        return self.get(f'sources.{source_name}.enabled', False)

    def get_enabled_sources(self) -> list[str]:
        """Get list of enabled source names.

        Returns:
            List of enabled source names
        """
        sources = self.get('sources', {})
        return [name for name, config in sources.items() if config.get('enabled', False)]

    def get_storage_path(self, key: str) -> Path:
        """Get storage path as Path object.

        Args:
            key: Storage key (e.g., 'data_dir', 'database')

        Returns:
            Path object
        """
        path_str = self.get(f'storage.{key}')
        if path_str is None:
            raise ValueError(f"Storage path not found: {key}")
        return Path(path_str)

    def ensure_directories(self):
        """Create all configured directories if they don't exist."""
        storage = self.get('storage', {})

        for key in ['data_dir', 'conversations_dir', 'exports_dir', 'backup_dir']:
            if key in storage:
                path = Path(storage[key])
                path.mkdir(parents=True, exist_ok=True)

    def to_dict(self) -> Dict[str, Any]:
        """Get full configuration as dictionary.

        Returns:
            Configuration dictionary
        """
        return self._config.copy()

    def reload(self):
        """Reload configuration from file."""
        self._load()

    @property
    def openai_api_key(self) -> Optional[str]:
        """Get OpenAI API key."""
        return self.get('openai.api_key')

    @property
    def embedding_model(self) -> str:
        """Get embedding model name."""
        return self.get('openai.embedding_model', 'text-embedding-3-small')

    @property
    def data_dir(self) -> Path:
        """Get data directory path."""
        return self.get_storage_path('data_dir')

    @property
    def database_path(self) -> Path:
        """Get database path."""
        return self.get_storage_path('database')

    @property
    def conversations_dir(self) -> Path:
        """Get conversations directory path."""
        return self.get_storage_path('conversations_dir')

    @property
    def exports_dir(self) -> Path:
        """Get exports directory path."""
        return self.get_storage_path('exports_dir')


# Global configuration instance
_config_instance: Optional[ConfigLoader] = None


def get_config(config_path: Optional[str] = None) -> ConfigLoader:
    """Get or create global configuration instance.

    Args:
        config_path: Path to config file (only used on first call)

    Returns:
        ConfigLoader instance
    """
    global _config_instance

    if _config_instance is None:
        _config_instance = ConfigLoader(config_path)

    return _config_instance


def reload_config():
    """Reload global configuration from file."""
    global _config_instance

    if _config_instance is not None:
        _config_instance.reload()


if __name__ == "__main__":
    # Test configuration loading
    config = get_config()
    print("Configuration loaded successfully!")
    print(f"Data directory: {config.data_dir}")
    print(f"Database: {config.database_path}")
    print(f"Enabled sources: {config.get_enabled_sources()}")
    print(f"OpenAI API key configured: {'Yes' if config.openai_api_key else 'No'}")

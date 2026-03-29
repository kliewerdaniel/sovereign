"""Configuration loader with YAML parsing and environment variable overrides."""

import yaml
import os
from typing import Dict, Any


def load_config(path: str = "./config/sovereign.yaml") -> Dict[str, Any]:
    """Load configuration with environment variable overrides.

    Environment variables use the prefix SOVEREIGN_ with double-underscore
    for nested keys. Example:
      SOVEREIGN_INFERENCE_CONFIG__TEMPERATURE=0.2
      -> inference_config.temperature = 0.2
    """
    with open(path) as f:
        config = yaml.safe_load(f)

    for key, value in os.environ.items():
        if key.startswith("SOVEREIGN_"):
            config_key = key[len("SOVEREIGN_"):].lower()
            parts = config_key.split("__")
            current = config
            for part in parts[:-1]:
                if part not in current:
                    current[part] = {}
                current = current[part]
            current[parts[-1]] = _coerce_env_value(value)

    return config


def _coerce_env_value(value: str) -> Any:
    """Coerce string environment variable to appropriate Python type."""
    if value.lower() in ("true", "false"):
        return value.lower() == "true"
    try:
        return int(value)
    except ValueError:
        pass
    try:
        return float(value)
    except ValueError:
        pass
    if value.startswith("[") and value.endswith("]"):
        return [v.strip().strip("'\"") for v in value[1:-1].split(",")]
    return value
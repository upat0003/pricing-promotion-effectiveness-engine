"""Configuration loading for the pricing and promotion effectiveness engine.

Every module reads runtime settings through :func:`load_config` rather than
hard-coding values, so the same codebase can run in ``dev`` mode (small
synthetic estate, fast iteration) or ``full`` mode (production-scale volumes)
by flipping one flag or setting an environment variable.
"""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "configs" / "config.yml"
DEFAULT_MONITORING_PATH = REPO_ROOT / "configs" / "monitoring.yml"

_ENV_DEV_MODE_FLAG = "PRICING_ENGINE_DEV_MODE"


@lru_cache(maxsize=8)
def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load and lightly post-process the core YAML configuration.

    The ``PRICING_ENGINE_DEV_MODE`` environment variable overrides the
    ``dev_mode`` flag in the file, which lets CI or a developer laptop force
    a fast run without editing tracked configuration.
    """
    with open(path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)

    env_override = os.environ.get(_ENV_DEV_MODE_FLAG)
    if env_override is not None:
        cfg["dev_mode"] = env_override.strip().lower() not in {"0", "false", "no"}

    cfg["active_volume_profile"] = "dev" if cfg.get("dev_mode", True) else "full"
    cfg["volumes_active"] = cfg["volumes"][cfg["active_volume_profile"]]
    return cfg


@lru_cache(maxsize=8)
def load_monitoring_config(path: str | Path = DEFAULT_MONITORING_PATH) -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def resolve_path(relative: str | Path) -> Path:
    """Resolve a path from configs/config.yml against the repository root."""
    p = Path(relative)
    return p if p.is_absolute() else REPO_ROOT / p


def get_path(key: str) -> Path:
    """Convenience accessor for configs['paths'][key], resolved to an absolute path."""
    cfg = load_config()
    return resolve_path(cfg["paths"][key])

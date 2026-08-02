"""Central logging configuration for all pipeline entry points."""
from __future__ import annotations

import logging
import logging.config
from pathlib import Path

import yaml

from python.utils.config import REPO_ROOT

_CONFIGURED = False


def setup_logging(config_path: str | Path = REPO_ROOT / "configs" / "logging.yml") -> None:
    """Configure logging exactly once per process, creating the log directory."""
    global _CONFIGURED
    if _CONFIGURED:
        return
    (REPO_ROOT / "artifacts").mkdir(parents=True, exist_ok=True)
    with open(config_path, "r", encoding="utf-8") as fh:
        cfg = yaml.safe_load(fh)
    logging.config.dictConfig(cfg)
    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    setup_logging()
    return logging.getLogger(f"pricing_engine.{name}")

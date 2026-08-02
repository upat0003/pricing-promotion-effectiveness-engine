"""Lightweight model version registry.

Every model training run in this project registers its version, training
timestamp, key metrics and the config it was trained with, so a governance
reviewer or an on-call analyst can answer "which model produced this
recommendation, when was it trained, and how did it perform" without
digging through logs. In production this would be Fabric's model registry
or MLflow; here it is a simple append-only CSV, which is the right level of
tooling for a project this size while keeping the same audit properties.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

import pandas as pd

from python.utils.config import get_path
from python.utils.logging_setup import get_logger

logger = get_logger("governance.model_registry")

REGISTRY_PATH_NAME = "model_registry.csv"


def _registry_path():
    path = get_path("artifacts") / REGISTRY_PATH_NAME
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def register_model_run(model_name: str, version: str, metrics: dict, notes: str = "") -> pd.DataFrame:
    path = _registry_path()
    row = {
        "model_name": model_name,
        "version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "metrics_json": json.dumps(metrics, default=str),
        "notes": notes,
    }
    if path.exists():
        registry = pd.read_csv(path)
        registry = pd.concat([registry, pd.DataFrame([row])], ignore_index=True)
    else:
        registry = pd.DataFrame([row])
    registry.to_csv(path, index=False)
    logger.info("Registered model run: %s v%s", model_name, version)
    return registry


def latest_versions() -> pd.DataFrame:
    path = _registry_path()
    if not path.exists():
        return pd.DataFrame()
    registry = pd.read_csv(path)
    return registry.sort_values("trained_at").groupby("model_name").tail(1).reset_index(drop=True)


if __name__ == "__main__":
    print(latest_versions())

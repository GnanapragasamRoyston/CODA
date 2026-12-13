"""Lecture des réglages du pipeline (config/settings.yaml)."""

from __future__ import annotations

from pathlib import Path

import yaml

from coda_pipeline.download import REPO_ROOT

DEFAULT_SETTINGS = REPO_ROOT / "config" / "settings.yaml"


def load_settings(path: Path = DEFAULT_SETTINGS) -> dict:
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f)

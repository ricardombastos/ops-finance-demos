"""Finds each demo's own code. An app lives in apps/<slug>/ and needs no engine changes."""
from __future__ import annotations

import importlib

from engine.config import repo_root
from engine.sources import SampleDuckDB


def list_apps() -> list[str]:
    return sorted(
        path.name for path in (repo_root() / "apps").iterdir()
        if (path / "config.yaml").exists() and not path.name.startswith("_")
    )


def sample_source(app: str, stories: bool = True, seed: int = 7) -> SampleDuckDB:
    module = importlib.import_module(f"apps.{app}.seed")
    return SampleDuckDB(module.build_tables(seed=seed, stories=stories))

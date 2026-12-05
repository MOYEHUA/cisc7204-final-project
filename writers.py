"""Output writers.

Rules enforced here, so no caller has to remember them:

* CSV is UTF-8 with BOM (so Windows Excel opens Chinese text correctly),
  carries no index column, keeps full numeric precision and a stable order.
* Sample-mode files always carry a ``data_scope`` column with the text
  ``SAMPLE — NOT POPULATION RESULTS`` so a copied table cannot be mistaken
  for a population result.
* JSON is strict: ``NaN``/``Infinity`` never reach the file, they become
  ``null``.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import schema

SCOPE_COLUMN = "data_scope"


def scope_label(mode: str) -> str:
    return schema.DATA_SCOPE_SAMPLE if mode == "sample" else schema.DATA_SCOPE_FULL


def sanitize(value):
    """Recursively convert to JSON-safe Python types."""

    if isinstance(value, dict):
        return {str(key): sanitize(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [sanitize(item) for item in value]
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return None if not math.isfinite(number) else number
    if isinstance(value, (np.bool_, bool)):
        return bool(value)
    if isinstance(value, (pd.Timestamp,)):
        return None if pd.isna(value) else value.isoformat()
    if value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, pd.Series):
        return [sanitize(item) for item in value.tolist()]
    return value


def write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(sanitize(payload), indent=2, ensure_ascii=False, allow_nan=False)
    path.write_text(text + "\n", encoding="utf-8")
    return path


def write_text(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def write_table(frame: pd.DataFrame, path: Path, *, mode: str) -> Path:
    """Write one summary table, marking the scope and keeping the row order."""

    path.parent.mkdir(parents=True, exist_ok=True)
    table = frame.copy()
    table.insert(0, SCOPE_COLUMN, scope_label(mode))
    table.to_csv(path, index=False, encoding="utf-8-sig", lineterminator="\n")
    return path


def relative_to(path: Path, root: Path) -> str:
    try:
        return str(Path(path).resolve().relative_to(Path(root).resolve()))
    except ValueError:
        return str(path)

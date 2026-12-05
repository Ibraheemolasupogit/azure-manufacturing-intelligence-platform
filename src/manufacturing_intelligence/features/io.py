"""IO helpers for governed M04 telemetry."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

JsonRecord = dict[str, Any]


def read_jsonl(path: Path) -> list[JsonRecord]:
    records: list[JsonRecord] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def telemetry_dataframe(path: Path) -> pd.DataFrame:
    """Load observable telemetry only (no labels)."""
    return pd.DataFrame(read_jsonl(path))


def labels_dataframe(path: Path) -> pd.DataFrame:
    """Load ground-truth labels for bounded evaluation."""
    return pd.DataFrame(read_jsonl(path))

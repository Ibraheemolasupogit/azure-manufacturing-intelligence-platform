"""Safeguards against pseudo-replication in industrial telemetry."""

from __future__ import annotations

from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.descriptive import numeric_summary


def aggregate_for_inference(
    frame: pd.DataFrame,
    *,
    unit_columns: list[str],
    value_column: str,
    aggregation: str = "mean",
    timestamp_column: str | None = None,
    temporal_floor: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Collapse repeated readings to analysis units before inferential tests."""
    metadata: dict[str, Any] = {
        "input_row_count": len(frame),
        "unit_columns": unit_columns,
        "value_column": value_column,
        "aggregation": aggregation,
    }
    if value_column not in frame.columns:
        metadata["error"] = "missing_value_column"
        return frame.iloc[0:0].copy(), metadata
    working = frame
    if timestamp_column and temporal_floor and timestamp_column in frame.columns:
        timestamps = pd.to_datetime(frame[timestamp_column], utc=True, errors="coerce")
        working = frame.copy()
        working["_eda_period"] = timestamps.dt.floor(temporal_floor).dt.strftime("%Y-%m-%d")
        unit_columns = [*unit_columns, "_eda_period"]
        metadata["temporal_floor"] = temporal_floor
    grouped = working.groupby(unit_columns, dropna=False, sort=True)[value_column]
    if aggregation == "median":
        collapsed = grouped.median(numeric_only=True).reset_index()
    else:
        collapsed = grouped.mean(numeric_only=True).reset_index()
    metadata["output_row_count"] = len(collapsed)
    metadata["pseudo_replication_avoided"] = (
        metadata["input_row_count"] - metadata["output_row_count"]
    )
    return collapsed, metadata


def repeated_observation_guard(
    frame: pd.DataFrame,
    *,
    entity_column: str,
    value_column: str,
) -> dict[str, Any]:
    if entity_column not in frame.columns:
        return {"available": False, "reason": "missing_entity_column"}
    counts = frame.groupby(entity_column, dropna=False).size()
    summary = numeric_summary(counts.to_numpy(dtype=float))
    return {
        "available": True,
        "entity_column": entity_column,
        "distinct_entities": int(counts.index.nunique()),
        "readings_per_entity": summary.to_mapping(),
        "max_readings_single_entity": int(counts.max()) if len(counts) else 0,
        "guidance": (
            "Use asset- or period-level aggregates before inferential comparisons; "
            "raw telemetry rows are not independent."
        ),
    }

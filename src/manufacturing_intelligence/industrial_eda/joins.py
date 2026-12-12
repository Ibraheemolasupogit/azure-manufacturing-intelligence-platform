"""Cross-domain join validation for industrial studies."""

from __future__ import annotations

from typing import Any

import pandas as pd  # type: ignore[import-untyped]


def validate_join_cardinality(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_key: str,
    right_key: str,
    join_name: str,
    max_left_matches_per_right: int = 1,
    max_right_matches_per_left: int = 50,
) -> dict[str, Any]:
    if left_key not in left.columns or right_key not in right.columns:
        return {
            "join_name": join_name,
            "valid": False,
            "reason": "missing_key_column",
        }
    left_counts = left.groupby(left_key, dropna=False).size()
    right_counts = right.groupby(right_key, dropna=False).size()
    merged = left.merge(
        right,
        left_on=left_key,
        right_on=right_key,
        how="inner",
        suffixes=("_left", "_right"),
    )
    duplicates_introduced = int(merged.duplicated().sum())
    left_fanout = int((left_counts > max_right_matches_per_left).sum())
    right_fanout = int((right_counts > max_left_matches_per_right).sum())
    violations: list[str] = []
    if left_fanout > 0:
        violations.append("left_key_high_cardinality")
    if right_fanout > 0:
        violations.append("right_key_high_cardinality")
    if duplicates_introduced > 0:
        violations.append("duplicate_rows_after_join")
    valid = len(violations) == 0 and len(merged) > 0
    return {
        "join_name": join_name,
        "valid": valid,
        "inner_row_count": len(merged),
        "distinct_left_keys": int(left[left_key].nunique(dropna=True)),
        "distinct_right_keys": int(right[right_key].nunique(dropna=True)),
        "duplicate_rows_after_join": duplicates_introduced,
        "violations": violations,
    }


def temporal_alignment_summary(
    left: pd.DataFrame,
    right: pd.DataFrame,
    *,
    left_time: str,
    right_time: str,
    join_keys: list[str],
) -> dict[str, Any]:
    missing = [
        column for column in [left_time, right_time, *join_keys] if column not in left.columns
    ]
    missing += [
        column
        for column in [right_time, *join_keys]
        if column in join_keys and column not in right.columns
    ]
    if missing:
        return {"available": False, "missing_columns": sorted(set(missing))}
    merged = left.merge(right, on=join_keys, how="inner", suffixes=("_left", "_right"))
    if merged.empty:
        return {"available": True, "paired_rows": 0, "median_abs_time_delta_seconds": None}
    left_ts = pd.to_datetime(merged[left_time], utc=True, errors="coerce")
    right_col = right_time if right_time in merged.columns else f"{right_time}_right"
    right_ts = pd.to_datetime(merged[right_col], utc=True, errors="coerce")
    delta = (left_ts - right_ts).dt.total_seconds().abs()
    return {
        "available": True,
        "paired_rows": len(merged),
        "median_abs_time_delta_seconds": float(delta.median()) if delta.notna().any() else None,
        "max_abs_time_delta_seconds": float(delta.max()) if delta.notna().any() else None,
    }

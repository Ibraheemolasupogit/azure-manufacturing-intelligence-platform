"""Descriptive profiling and distribution summaries."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.definitions import OUTLIER_METHOD_IQR
from manufacturing_intelligence.industrial_eda.types import AnalysisLimitation, NumericSummary


def profile_dataframe(frame: pd.DataFrame) -> dict[str, Any]:
    """Column-level schema and quality profile."""
    rows: list[dict[str, Any]] = []
    for column in frame.columns:
        series = frame[column]
        dtype = str(series.dtype)
        non_null = int(series.notna().sum())
        null_count = int(series.isna().sum())
        duplicate_values = int(series.duplicated().sum()) if non_null else 0
        unique_count = int(series.nunique(dropna=True))
        rows.append(
            {
                "column": str(column),
                "dtype": dtype,
                "non_null_count": non_null,
                "missing_count": null_count,
                "missing_fraction": (null_count / len(frame)) if len(frame) else 0.0,
                "unique_count": unique_count,
                "duplicate_value_count": duplicate_values,
            }
        )
    duplicate_rows = int(frame.duplicated().sum()) if len(frame) else 0
    return {
        "row_count": len(frame),
        "column_count": len(frame.columns),
        "duplicate_row_count": duplicate_rows,
        "columns": rows,
    }


def numeric_summary(values: np.ndarray | pd.Series) -> NumericSummary:
    array = np.asarray(values, dtype=float)
    finite = array[np.isfinite(array)]
    count = int(finite.size)
    missing = int(array.size - count)
    limitations: list[AnalysisLimitation] = []
    if count == 0:
        limitations.append(AnalysisLimitation("empty_sample", "No finite numeric values."))
        return NumericSummary(
            count=0,
            missing_count=missing,
            mean=None,
            median=None,
            variance=None,
            std_dev=None,
            iqr=None,
            mad=None,
            min_value=None,
            max_value=None,
            q25=None,
            q75=None,
            limitations=tuple(limitations),
        )
    if count == 1:
        limitations.append(
            AnalysisLimitation("singleton_sample", "Dispersion statistics undefined.")
        )
    mean = float(np.mean(finite))
    median = float(np.median(finite))
    variance = float(np.var(finite, ddof=1)) if count > 1 else None
    std_dev = float(math.sqrt(variance)) if variance is not None else None
    q25, q75 = (float(np.quantile(finite, 0.25)), float(np.quantile(finite, 0.75)))
    iqr = q75 - q25
    mad = float(np.median(np.abs(finite - median)))
    return NumericSummary(
        count=count,
        missing_count=missing,
        mean=mean,
        median=median,
        variance=variance,
        std_dev=std_dev,
        iqr=iqr,
        mad=mad,
        min_value=float(np.min(finite)),
        max_value=float(np.max(finite)),
        q25=q25,
        q75=q75,
        limitations=tuple(limitations),
    )


def outlier_diagnostics(values: np.ndarray | pd.Series) -> dict[str, Any]:
    summary = numeric_summary(values)
    limitations = list(summary.limitations)
    if summary.count < 4 or summary.iqr is None or summary.q25 is None or summary.q75 is None:
        limitations.append(
            AnalysisLimitation(
                "insufficient_for_iqr", "Need at least four values for IQR outliers."
            )
        )
        return {
            "method": OUTLIER_METHOD_IQR,
            "outlier_count": None,
            "outlier_fraction": None,
            "lower_fence": None,
            "upper_fence": None,
            "limitations": [{"code": item.code, "message": item.message} for item in limitations],
        }
    lower_fence = summary.q25 - 1.5 * summary.iqr
    upper_fence = summary.q75 + 1.5 * summary.iqr
    array = np.asarray(values, dtype=float)
    finite = array[np.isfinite(array)]
    outliers = (finite < lower_fence) | (finite > upper_fence)
    outlier_count = int(np.sum(outliers))
    return {
        "method": OUTLIER_METHOD_IQR,
        "outlier_count": outlier_count,
        "outlier_fraction": outlier_count / summary.count,
        "lower_fence": lower_fence,
        "upper_fence": upper_fence,
        "limitations": [{"code": item.code, "message": item.message} for item in limitations],
    }


def summarise_by_groups(
    frame: pd.DataFrame,
    *,
    group_columns: list[str],
    value_column: str,
) -> list[dict[str, Any]]:
    if value_column not in frame.columns:
        return []
    rows: list[dict[str, Any]] = []
    for keys, group in frame.groupby(group_columns, dropna=False, sort=True):
        key_map = dict(
            zip(group_columns, keys if isinstance(keys, tuple) else (keys,), strict=True)
        )
        summary = numeric_summary(group[value_column])
        rows.append({**key_map, "metric": value_column, **summary.to_mapping()})
    return rows

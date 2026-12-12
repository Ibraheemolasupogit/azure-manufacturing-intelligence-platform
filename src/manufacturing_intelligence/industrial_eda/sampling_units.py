"""Statistical unit validation for industrial inference."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.definitions import MIN_INFERENTIAL_SAMPLE
from manufacturing_intelligence.industrial_eda.inferential import (
    cohens_d,
    compare_two_groups,
    mean_confidence_interval,
)
from manufacturing_intelligence.industrial_eda.types import (
    AnalysisLimitation,
    ComparisonResult,
    ConfidenceIntervalResult,
)

MIN_INDEPENDENT_UNITS = MIN_INFERENTIAL_SAMPLE


def count_independent_units(frame: pd.DataFrame, unit_columns: list[str]) -> int:
    """Distinct analysis units (e.g. machines) before repeated observations."""
    if not unit_columns or frame.empty:
        return 0
    missing = [column for column in unit_columns if column not in frame.columns]
    if missing:
        return 0
    return int(frame.drop_duplicates(subset=unit_columns).shape[0])


def count_independent_units_by_group(
    frame: pd.DataFrame,
    *,
    unit_columns: list[str],
    group_column: str,
) -> dict[Any, int]:
    if group_column not in frame.columns:
        return {}
    counts: dict[Any, int] = {}
    for group_value, subset in frame.groupby(group_column, dropna=False, sort=True):
        counts[group_value] = count_independent_units(subset, unit_columns)
    return counts


def unit_inference_metadata(
    frame: pd.DataFrame,
    *,
    unit_columns: list[str],
    observation_label: str = "rows",
) -> dict[str, Any]:
    unit_count = count_independent_units(frame, unit_columns)
    return {
        "independent_unit_columns": unit_columns,
        "independent_unit_count": unit_count,
        "observation_count": len(frame),
        "observation_label": observation_label,
        "minimum_independent_units_for_inference": MIN_INDEPENDENT_UNITS,
    }


def mean_confidence_interval_independent_units(
    values: np.ndarray,
    *,
    independent_unit_count: int,
    confidence_level: float = 0.95,
    observation_count: int | None = None,
) -> ConfidenceIntervalResult:
    """CI only when there are enough independent units supporting the aggregates."""
    clean = values[np.isfinite(values)]
    obs_count = int(observation_count if observation_count is not None else clean.size)
    limitations: list[AnalysisLimitation] = []
    if obs_count > independent_unit_count > 0:
        limitations.append(
            AnalysisLimitation(
                "pseudoreplication_repeated_observations_per_unit",
                (
                    f"{obs_count} observations map to {independent_unit_count} independent units; "
                    "row-level or period-level aggregates are not interchangeable "
                    "with asset counts."
                ),
            )
        )
        return ConfidenceIntervalResult(
            method="student_t_mean",
            point_estimate=float(np.mean(clean)) if clean.size else None,
            lower=None,
            upper=None,
            confidence_level=confidence_level,
            sample_size=obs_count,
            assumptions=("independent_units", "approximately_normal_or_large_n"),
            limitations=tuple(limitations),
        )
    if independent_unit_count < MIN_INDEPENDENT_UNITS:
        limitations.append(
            AnalysisLimitation(
                "insufficient_independent_units",
                (
                    f"Need at least {MIN_INDEPENDENT_UNITS} independent units; "
                    f"observed {independent_unit_count}."
                ),
            )
        )
        return ConfidenceIntervalResult(
            method="student_t_mean",
            point_estimate=float(np.mean(clean)) if clean.size else None,
            lower=None,
            upper=None,
            confidence_level=confidence_level,
            sample_size=obs_count,
            assumptions=("independent_units", "approximately_normal_or_large_n"),
            limitations=tuple(limitations),
        )
    result = mean_confidence_interval(values, confidence_level=confidence_level)
    merged = list(result.limitations)
    merged.append(
        AnalysisLimitation(
            "unit_level_aggregation",
            f"Inference references {independent_unit_count} independent units.",
        )
    )
    return ConfidenceIntervalResult(
        method=result.method,
        point_estimate=result.point_estimate,
        lower=result.lower,
        upper=result.upper,
        confidence_level=result.confidence_level,
        sample_size=result.sample_size,
        assumptions=("independent_units", "approximately_normal_or_large_n"),
        limitations=tuple(merged),
    )


def compare_two_groups_independent_units(
    group_a: np.ndarray,
    group_b: np.ndarray,
    *,
    independent_units_a: int,
    independent_units_b: int,
    group_a_label: str = "A",
    group_b_label: str = "B",
    prefer_parametric: bool = True,
) -> ComparisonResult:
    limitations: list[AnalysisLimitation] = []
    if independent_units_a < MIN_INDEPENDENT_UNITS or independent_units_b < MIN_INDEPENDENT_UNITS:
        clean_a = group_a[np.isfinite(group_a)]
        clean_b = group_b[np.isfinite(group_b)]
        limitations.append(
            AnalysisLimitation(
                "insufficient_independent_units",
                (
                    "Group comparison requires at least "
                    f"{MIN_INDEPENDENT_UNITS} independent units per group; "
                    f"observed {independent_units_a} and {independent_units_b}."
                ),
            )
        )
        effect = cohens_d(clean_a, clean_b)
        return ComparisonResult(
            test_name="unavailable",
            statistic=None,
            p_value=None,
            effect_size_name="cohens_d_descriptive",
            effect_size=effect,
            group_a_label=group_a_label,
            group_b_label=group_b_label,
            group_a_n=int(clean_a.size),
            group_b_n=int(clean_b.size),
            assumption_checks={
                "independent_units_a": independent_units_a,
                "independent_units_b": independent_units_b,
            },
            limitations=tuple(limitations),
            practical_note="Effect size is descriptive only; inferential test suppressed.",
        )
    return compare_two_groups(
        group_a,
        group_b,
        group_a_label=group_a_label,
        group_b_label=group_b_label,
        prefer_parametric=prefer_parametric,
    )


def suppressed_row_level_comparison(
    group_a: np.ndarray,
    group_b: np.ndarray,
    *,
    reason_code: str,
    message: str,
    group_a_label: str,
    group_b_label: str,
) -> ComparisonResult:
    """Descriptive effect size without row-level inferential claims."""
    clean_a = group_a[np.isfinite(group_a)]
    clean_b = group_b[np.isfinite(group_b)]
    effect = cohens_d(clean_a, clean_b)
    return ComparisonResult(
        test_name="unavailable",
        statistic=None,
        p_value=None,
        effect_size_name="cohens_d_descriptive",
        effect_size=effect,
        group_a_label=group_a_label,
        group_b_label=group_b_label,
        group_a_n=int(clean_a.size),
        group_b_n=int(clean_b.size),
        assumption_checks={"suppression_reason": reason_code},
        limitations=(
            AnalysisLimitation(
                reason_code,
                message,
            ),
        ),
        practical_note="Row-level readings are not independent; inference suppressed.",
    )


QUALITY_INSPECTION_UNIT_COLUMNS = ("machine_id",)

CONDITIONAL_INDEPENDENCE_ASSUMPTION = (
    "Conditional independence assumes repeated inspections on the same machine "
    "are exchangeable only for descriptive summaries; inferential statistics "
    "require machine-level aggregation with sufficient independent machines."
)


def quality_inspection_unit_metadata(
    frame: pd.DataFrame,
    *,
    machine_column: str = "machine_id",
) -> dict[str, Any]:
    """Disclose repeated machine/product/batch structure for inspection rows."""
    observation_count = len(frame)
    machine_count = (
        count_independent_units(frame, [machine_column]) if machine_column in frame.columns else 0
    )
    batch_count = count_independent_units(frame, ["batch_id"]) if "batch_id" in frame.columns else 0
    product_count = (
        count_independent_units(frame, ["product_id"]) if "product_id" in frame.columns else 0
    )
    inspection_count = (
        count_independent_units(frame, ["inspection_id"])
        if "inspection_id" in frame.columns
        else observation_count
    )
    return {
        "observation_count": observation_count,
        "distinct_batch_ids": batch_count,
        "distinct_machine_ids": machine_count,
        "distinct_product_ids": product_count,
        "distinct_inspection_ids": inspection_count,
        "independent_unit_columns": [machine_column],
        "independent_unit_count": machine_count,
        "batch_id_uniqueness_implies_independence": False,
        "conditional_independence_assumption": CONDITIONAL_INDEPENDENCE_ASSUMPTION,
        "minimum_independent_units_for_inference": MIN_INDEPENDENT_UNITS,
    }


def assess_measurement_comparability(
    frame: pd.DataFrame,
    *,
    metric_column: str,
    value_column: str,
) -> dict[str, Any]:
    if metric_column not in frame.columns or value_column not in frame.columns:
        return {"pooling_allowed": False, "reason": "missing_columns"}
    metrics = frame[metric_column].dropna().astype(str).unique().tolist()
    if len(metrics) <= 1:
        return {
            "pooling_allowed": True,
            "metrics": metrics,
            "strata_count": len(metrics),
        }
    strata = []
    for metric in sorted(metrics):
        subset = frame.loc[frame[metric_column].astype(str) == metric, value_column]
        strata.append(
            {
                "quality_metric": metric,
                "observation_count": int(subset.notna().sum()),
            }
        )
    return {
        "pooling_allowed": False,
        "reason": "incompatible_measurement_characteristics",
        "metrics": metrics,
        "strata": strata,
        "guidance": "Inferential summaries must be stratified by quality_metric.",
    }

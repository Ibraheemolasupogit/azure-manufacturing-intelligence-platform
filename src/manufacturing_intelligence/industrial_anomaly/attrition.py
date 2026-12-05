"""Evaluation support and attrition reporting."""

from __future__ import annotations

from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_anomaly.label_maturity import (
    AnomalyExclusionReason,
    legacy_survival_label_eligible,
)


def build_attrition_report(
    scored_frame: pd.DataFrame,
    joined_frame: pd.DataFrame,
    metrics_frame: pd.DataFrame,
    *,
    ground_truth_field: str = "is_anomalous",
    exclude_warmup: bool = True,
) -> dict[str, Any]:
    """Summarize row counts from scoring through metric eligibility."""
    legacy_eligible = legacy_survival_label_eligible(joined_frame)
    anomaly_matured = joined_frame["anomaly_label_matured"]
    warmup = joined_frame["feature_warmup_flag"]

    metrics_eligible = metrics_frame
    reason_counts = joined_frame["anomaly_exclusion_reason"].value_counts().astype(int).to_dict()
    support = _class_support(metrics_eligible, ground_truth_field)
    asset_ids = (
        sorted(metrics_eligible["machine_id"].astype(str).unique())
        if "machine_id" in metrics_eligible.columns
        else []
    )
    per_scenario = _per_group_support(metrics_eligible, ground_truth_field, "fault_category")
    return {
        "total_operational_scores": len(scored_frame),
        "joined_to_labels": len(joined_frame),
        "legacy_survival_label_eligible": int(legacy_eligible.sum()),
        "anomaly_label_matured": int(anomaly_matured.sum()),
        "metrics_eligible_rows": len(metrics_eligible),
        "warmup_excluded": exclude_warmup,
        "exclusion_reason_counts": reason_counts,
        "excluded_by_reason": {
            reason.value: int((joined_frame["anomaly_exclusion_reason"] == reason.value).sum())
            for reason in AnomalyExclusionReason
            if reason != AnomalyExclusionReason.INCLUDED
        },
        "warmup_rows": int(warmup.sum()),
        "class_support": support,
        "independent_asset_count": len(asset_ids),
        "independent_assets": asset_ids,
        "per_scenario_support": per_scenario,
        "attrition_note": (
            "legacy_survival_label_eligible applies M04 label_available_time <= observation_time "
            "(appropriate for survival/TTF fields, not is_anomalous regime labels)."
        ),
    }


def _class_support(frame: pd.DataFrame, ground_truth_field: str) -> dict[str, int]:
    if frame.empty or ground_truth_field not in frame.columns:
        return {"positive": 0, "negative": 0, "total": 0}
    truth = frame[ground_truth_field].astype(bool)
    positive = int(truth.sum())
    negative = int((~truth).sum())
    return {"positive": positive, "negative": negative, "total": len(frame)}


def _per_group_support(
    frame: pd.DataFrame,
    ground_truth_field: str,
    group_col: str,
) -> dict[str, Any]:
    if group_col not in frame.columns:
        return {}
    grouped: dict[str, Any] = {}
    for key, group in frame.groupby(group_col, sort=True):
        grouped[str(key)] = _class_support(group, ground_truth_field)
    return grouped

"""Ground-truth and leakage guards for feature pipelines."""

from __future__ import annotations

from manufacturing_intelligence.common.exceptions import DataContractError

GROUND_TRUTH_LABEL_COLUMNS: frozenset[str] = frozenset(
    {
        "label_id",
        "is_anomalous",
        "fault_category",
        "fault_severity",
        "failure_observed_by_prediction_time",
        "remaining_useful_life_hours",
        "time_to_failure_hours",
        "right_censored",
        "maintenance_intervention",
        "recovery_indicator",
        "event_time",
        "label_available_time",
        "prediction_time",
        "scenario_assignment",
        "trajectory_key",
    }
)

TELEMETRY_FORBIDDEN_IN_FEATURES: frozenset[str] = frozenset(
    {
        *GROUND_TRUTH_LABEL_COLUMNS,
        "failed_at",
        "failure_id",
        "fault_id",
        "onset_at",
    }
)


def assert_features_exclude_ground_truth(feature_columns: list[str]) -> None:
    """Reject feature columns that encode labels or future outcomes."""
    blocked = [column for column in feature_columns if column in TELEMETRY_FORBIDDEN_IN_FEATURES]
    if blocked:
        raise DataContractError(
            "Ground-truth or outcome columns cannot be model features: "
            + ", ".join(sorted(blocked))
        )

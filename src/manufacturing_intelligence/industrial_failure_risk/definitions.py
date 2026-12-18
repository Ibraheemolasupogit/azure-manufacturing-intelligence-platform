"""Versioned constants for industrial failure-risk evaluation."""

from __future__ import annotations

FAILURE_RISK_FRAMEWORK_VERSION = "1.0.0"
DEFAULT_PREDICTION_HORIZON_HOURS = 48.0
MIN_TRAIN_POSITIVES = 2
MIN_TRAIN_NEGATIVES = 2
MIN_CALIBRATION_SAMPLES = 12
MIN_EVAL_POSITIVES = 1
MIN_EVAL_NEGATIVES = 1
MIN_INDEPENDENT_ASSETS_EVAL = 3
MIN_ROWS_RANDOM_FOREST = 40

FORBIDDEN_FEATURE_COLUMNS: frozenset[str] = frozenset(
    {
        "failure_observed_by_prediction_time",
        "is_anomalous",
        "fault_category",
        "fault_severity",
        "event_time",
        "label_available_time",
        "time_to_failure_hours",
        "remaining_useful_life_hours",
        "right_censored",
        "runtime_hours",
        "service_hours_since_maintenance",
        "trajectory",
        "failure_id",
        "failure_mode",
    }
)

DISCLAIMER_SYNTHETIC = (
    "Synthetic fault-scenario data only; failure-risk metrics are methodological, not plant KPIs."
)

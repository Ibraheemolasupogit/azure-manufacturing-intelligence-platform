"""Feature allowlist and leakage guards for failure-risk models."""

from __future__ import annotations

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.features.industrial import (
    IndustrialFeatureSettings,
    build_industrial_features,
    model_feature_columns,
)
from manufacturing_intelligence.industrial_failure_risk.definitions import FORBIDDEN_FEATURE_COLUMNS

_EXCLUDED_FROM_ALLOWLIST = frozenset({"runtime_hours", "service_hours_since_maintenance"})


def failure_risk_feature_columns(settings: IndustrialFeatureSettings | None = None) -> list[str]:
    """Observable-only features permitted at prediction time (excludes TD-M04-EXPOSURE runtime)."""
    columns = [
        column
        for column in model_feature_columns(settings)
        if column not in _EXCLUDED_FROM_ALLOWLIST
    ]
    assert_failure_risk_feature_allowlist(columns)
    return columns


def build_failure_risk_features(
    telemetry_frame: pd.DataFrame,
    settings: IndustrialFeatureSettings | None = None,
) -> pd.DataFrame:

    features = build_industrial_features(telemetry_frame, settings)
    columns = failure_risk_feature_columns(settings)
    keep = [
        "sensor_event_id",
        "observation_time",
        "machine_id",
        "sensor_type",
        "measurement_unit",
        "feature_warmup_flag",
        *columns,
    ]
    missing = [column for column in keep if column not in features.columns]
    if missing:
        raise DataContractError(f"Missing expected feature columns: {missing}")
    return features.loc[:, keep].copy()


def assert_failure_risk_feature_allowlist(columns: list[str]) -> None:
    overlap = FORBIDDEN_FEATURE_COLUMNS.intersection(columns)
    if overlap:
        raise DataContractError(
            f"Forbidden columns present in feature allowlist: {sorted(overlap)}"
        )


def assert_frame_excludes_forbidden(frame: pd.DataFrame) -> None:
    overlap = FORBIDDEN_FEATURE_COLUMNS.intersection(frame.columns)
    if overlap:
        raise DataContractError(f"Forbidden columns in model matrix: {sorted(overlap)}")

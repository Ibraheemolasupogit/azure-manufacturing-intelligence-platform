"""Leakage-safe industrial feature engineering (UPGRADE-M05)."""

from manufacturing_intelligence.features.guards import (
    GROUND_TRUTH_LABEL_COLUMNS,
    assert_features_exclude_ground_truth,
)
from manufacturing_intelligence.features.industrial import (
    DEFAULT_ASSET_GRAIN,
    build_industrial_features,
    model_feature_columns,
    normalize_telemetry_frame,
)

__all__ = [
    "DEFAULT_ASSET_GRAIN",
    "GROUND_TRUTH_LABEL_COLUMNS",
    "assert_features_exclude_ground_truth",
    "build_industrial_features",
    "model_feature_columns",
    "normalize_telemetry_frame",
]

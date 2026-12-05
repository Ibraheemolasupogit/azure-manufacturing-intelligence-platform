"""Point-in-time industrial telemetry features without future leakage."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.features.guards import assert_features_exclude_ground_truth

DEFAULT_ASSET_GRAIN: tuple[str, ...] = ("machine_id", "sensor_type", "measurement_unit")

_VALUE_ALIASES = ("observation_value", "sensor_value", "measurement")
_TIME_ALIASES = ("observation_time", "event_timestamp", "timestamp")


@dataclass(frozen=True)
class IndustrialFeatureSettings:
    """Temporal contracts for industrial feature generation."""

    asset_grain: tuple[str, ...] = DEFAULT_ASSET_GRAIN
    lag_steps: tuple[int, ...] = (1, 2)
    rolling_windows: tuple[int, ...] = (3, 5)
    minimum_warmup_observations: int = 3
    duplicate_timestamp_policy: str = "keep_last"


def normalize_telemetry_frame(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize M04 telemetry columns to a single observation-time/value schema."""
    normalized = frame.copy()
    value_col = next((name for name in _VALUE_ALIASES if name in normalized.columns), None)
    time_col = next((name for name in _TIME_ALIASES if name in normalized.columns), None)
    if value_col is None or time_col is None:
        raise ValueError("Telemetry frame requires an observation value and timestamp column")
    if value_col != "observation_value":
        normalized["observation_value"] = pd.to_numeric(normalized[value_col], errors="coerce")
    else:
        normalized["observation_value"] = pd.to_numeric(
            normalized["observation_value"], errors="coerce"
        )
    if time_col != "observation_time":
        normalized["observation_time"] = pd.to_datetime(normalized[time_col], utc=True)
    else:
        normalized["observation_time"] = pd.to_datetime(normalized["observation_time"], utc=True)
    if "sensor_event_id" not in normalized.columns:
        normalized["sensor_event_id"] = normalized.index.astype(str)
    return normalized


def build_industrial_features(
    frame: pd.DataFrame,
    settings: IndustrialFeatureSettings | None = None,
) -> pd.DataFrame:
    """Build causal industrial features per asset grain."""
    active = settings or IndustrialFeatureSettings()
    base = normalize_telemetry_frame(frame)
    sort_cols = [*active.asset_grain, "observation_time", "sensor_event_id"]
    ordered = base.sort_values(sort_cols, ignore_index=True)
    ordered = _dedupe_timestamps(ordered, active.asset_grain, active.duplicate_timestamp_policy)
    pieces: list[pd.DataFrame] = []
    for _keys, group in ordered.groupby(list(active.asset_grain), sort=True):
        pieces.append(_features_for_group(group, active))
    features = pd.concat(pieces, ignore_index=True)
    assert_features_exclude_ground_truth(model_feature_columns(active))
    return features.sort_values(sort_cols, ignore_index=True)


def model_feature_columns(settings: IndustrialFeatureSettings | None = None) -> list[str]:
    """Return observable-only feature columns for anomaly models."""
    active = settings or IndustrialFeatureSettings()
    columns: list[str] = []
    for lag in active.lag_steps:
        columns.append(f"lag_{lag}_observation")
    for window in active.rolling_windows:
        columns.extend(
            [
                f"rolling_mean_{window}",
                f"rolling_std_{window}",
                f"rolling_median_{window}",
            ]
        )
    columns.extend(
        [
            "rate_of_change_1",
            "baseline_deviation_median",
            "observation_missing_flag",
            "threshold_span_position",
            "runtime_hours",
            "service_hours_since_maintenance",
            "degradation_index",
        ]
    )
    assert_features_exclude_ground_truth(columns)
    return columns


def _dedupe_timestamps(
    frame: pd.DataFrame, asset_grain: tuple[str, ...], policy: str
) -> pd.DataFrame:
    keep = "last" if policy == "keep_last" else "first"
    keyed = frame.copy()
    keyed["duplicate_timestamp_flag"] = keyed.duplicated(
        subset=[*asset_grain, "observation_time"], keep=False
    )
    return keyed.drop_duplicates(subset=[*asset_grain, "observation_time"], keep=keep)


def _features_for_group(group: pd.DataFrame, settings: IndustrialFeatureSettings) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    prior_values: list[float] = []
    for record in group.to_dict("records"):
        raw = record["observation_value"]
        missing = raw is None or (isinstance(raw, float) and np.isnan(raw)) or raw == ""
        value = float(raw) if not missing else float("nan")
        history = list(prior_values)
        row: dict[str, object] = {
            "sensor_event_id": record["sensor_event_id"],
            "observation_time": record["observation_time"],
            "observation_value": value,
            "observation_missing_flag": int(missing),
            "duplicate_timestamp_flag": bool(record.get("duplicate_timestamp_flag", False)),
        }
        for field in (
            "machine_id",
            "sensor_type",
            "measurement_unit",
            "plant_id",
            "line_id",
            "sensor_id",
            "warning_threshold",
            "critical_threshold",
            "runtime_hours",
            "service_hours_since_maintenance",
            "degradation_index",
        ):
            if field in record:
                row[field] = record[field]
        valid_history = [item for item in history if not np.isnan(item)]
        for lag in settings.lag_steps:
            row[f"lag_{lag}_observation"] = (
                valid_history[-lag] if len(valid_history) >= lag else float("nan")
            )
        prior_for_roll = valid_history
        for window in settings.rolling_windows:
            window_values = prior_for_roll[-window:]
            if len(window_values) >= window:
                series = pd.Series(window_values, dtype="float64")
                row[f"rolling_mean_{window}"] = float(series.mean())
                row[f"rolling_std_{window}"] = (
                    float(series.std(ddof=0)) if len(window_values) > 1 else 0.0
                )
                row[f"rolling_median_{window}"] = float(series.median())
            else:
                row[f"rolling_mean_{window}"] = float("nan")
                row[f"rolling_std_{window}"] = float("nan")
                row[f"rolling_median_{window}"] = float("nan")
        if valid_history:
            row["rate_of_change_1"] = value - valid_history[-1] if not missing else float("nan")
            baseline = float(pd.Series(valid_history, dtype="float64").median())
            row["baseline_deviation_median"] = value - baseline if not missing else float("nan")
        else:
            row["rate_of_change_1"] = float("nan")
            row["baseline_deviation_median"] = float("nan")
        span = float(record.get("critical_threshold", 1.0)) - float(
            record.get("warning_threshold", 0.0)
        )
        span = span if span != 0.0 else 1.0
        if not missing:
            row["threshold_span_position"] = (
                value - float(record.get("warning_threshold", 0.0))
            ) / span
        else:
            row["threshold_span_position"] = float("nan")
        warmup_obs = len(valid_history) + (0 if missing else 1)
        row["warmup_observation_count"] = warmup_obs
        row["feature_warmup_flag"] = warmup_obs < settings.minimum_warmup_observations
        row["sufficient_history_flag"] = len(valid_history) >= settings.minimum_warmup_observations
        rows.append(row)
        if not missing:
            prior_values.append(value)
    return pd.DataFrame(rows)

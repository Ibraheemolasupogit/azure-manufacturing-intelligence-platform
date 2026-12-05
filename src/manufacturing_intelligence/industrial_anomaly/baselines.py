"""Operational and batch-diagnostic anomaly baselines."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal

import numpy as np
import pandas as pd  # type: ignore[import-untyped]
from sklearn.ensemble import IsolationForest  # type: ignore[import-untyped]

from manufacturing_intelligence.features.industrial import (
    IndustrialFeatureSettings,
    model_feature_columns,
)
from manufacturing_intelligence.features.partitioning import (
    ChronologicalPartitionMetadata,
    slice_partition,
)

ScoringRegime = Literal["operational", "batch_diagnostic"]


@dataclass(frozen=True)
class RobustZScoreCalibration:
    threshold: float


@dataclass(frozen=True)
class IsolationForestCalibration:
    score_threshold: float
    contamination: float
    n_estimators: int
    random_seed: int


@dataclass(frozen=True)
class OperationalModelBundle:
    asset_grain: tuple[str, ...]
    feature_columns: tuple[str, ...]
    if_models: dict[tuple[str, ...], IsolationForest]
    if_calibration: IsolationForestCalibration
    z_calibration: RobustZScoreCalibration
    minimum_training_rows: int


def robust_zscore_constants() -> tuple[float, float]:
    return 0.6745, 3.5


def score_operational_robust_z(
    features: pd.DataFrame,
    *,
    settings: IndustrialFeatureSettings,
    threshold: float,
    asset_grain: tuple[str, ...] | None = None,
) -> pd.DataFrame:
    """Causal expanding robust z-score using only prior observations per asset grain."""
    grain = asset_grain or settings.asset_grain
    ordered = features.sort_values([*grain, "observation_time", "sensor_event_id"]).copy()
    rows: list[dict[str, Any]] = []
    for _keys, group in ordered.groupby(list(grain), sort=True):
        history: list[float] = []
        for record in group.to_dict("records"):
            value = record.get("observation_value")
            missing = value is None or (isinstance(value, float) and np.isnan(value))
            robust_z = 0.0
            status = "insufficient_history"
            flag = False
            if not missing and len(history) >= settings.minimum_warmup_observations:
                series = pd.Series(history, dtype="float64")
                median = float(series.median())
                mad = float((series - median).abs().median())
                if mad == 0.0:
                    status = "zero_mad_fallback"
                else:
                    robust_z = 0.6745 * (float(value) - median) / mad
                    flag = abs(robust_z) >= threshold
                    status = "calculated"
            rows.append(
                {
                    "sensor_event_id": record["sensor_event_id"],
                    "robust_zscore": robust_z,
                    "robust_zscore_abs": abs(robust_z),
                    "robust_zscore_threshold": threshold,
                    "robust_zscore_anomaly_flag": flag,
                    "robust_zscore_status": status,
                    "scoring_regime": "operational",
                }
            )
            if not missing:
                history.append(float(value))
    return pd.DataFrame(rows)


def fit_operational_isolation_forest(
    train_features: pd.DataFrame,
    *,
    settings: IndustrialFeatureSettings,
    calibration: IsolationForestCalibration,
) -> OperationalModelBundle:
    """Fit Isolation Forest on the training partition only."""
    feature_cols = tuple(model_feature_columns(settings))
    models: dict[tuple[str, ...], IsolationForest] = {}
    grain = settings.asset_grain
    grouped = train_features.groupby(list(grain), sort=True)
    for keys, group in grouped:
        key = keys if isinstance(keys, tuple) else (keys,)
        matrix = _matrix(group, feature_cols)
        if len(matrix) < settings.minimum_warmup_observations:
            continue
        model = IsolationForest(
            n_estimators=calibration.n_estimators,
            contamination=calibration.contamination,
            random_state=calibration.random_seed,
        )
        model.fit(matrix)
        models[key] = model
    return OperationalModelBundle(
        asset_grain=grain,
        feature_columns=feature_cols,
        if_models=models,
        if_calibration=calibration,
        z_calibration=RobustZScoreCalibration(threshold=robust_zscore_constants()[1]),
        minimum_training_rows=settings.minimum_warmup_observations,
    )


def calibrate_robust_z_threshold(
    calibration_features: pd.DataFrame,
    *,
    settings: IndustrialFeatureSettings,
    initial_threshold: float,
    target_false_positive_rate: float,
) -> RobustZScoreCalibration:
    """Calibrate z-score threshold on the calibration partition only."""
    scored = score_operational_robust_z(
        calibration_features,
        settings=settings,
        threshold=initial_threshold,
    )
    labels = calibration_features[["sensor_event_id", "sufficient_history_flag"]].merge(
        scored, on="sensor_event_id"
    )
    calculated = labels["robust_zscore_status"] == "calculated"
    eligible = labels[labels["sufficient_history_flag"] & calculated]
    if eligible.empty:
        return RobustZScoreCalibration(threshold=initial_threshold)
    abs_z = eligible["robust_zscore_abs"].astype(float)
    quantile = min(0.999, max(0.5, 1.0 - target_false_positive_rate))
    threshold = float(np.quantile(abs_z, quantile))
    threshold = max(threshold, initial_threshold * 0.5)
    return RobustZScoreCalibration(threshold=threshold)


def calibrate_isolation_forest_threshold(
    calibration_features: pd.DataFrame,
    bundle: OperationalModelBundle,
) -> float:
    """Choose an out-of-sample score threshold using calibration scores only."""
    scores: list[float] = []
    grain = bundle.asset_grain
    ordered = calibration_features.sort_values([*grain, "observation_time", "sensor_event_id"])
    for keys, group in ordered.groupby(list(grain), sort=True):
        key = keys if isinstance(keys, tuple) else (keys,)
        model = bundle.if_models.get(key)
        if model is None or len(group) < bundle.minimum_training_rows:
            continue
        matrix = _matrix(group, bundle.feature_columns)
        scores.extend((-model.decision_function(matrix)).tolist())
    if not scores:
        return 0.0
    contamination = bundle.if_calibration.contamination
    return float(np.quantile(scores, 1.0 - contamination))


def score_operational_isolation_forest(
    features: pd.DataFrame,
    *,
    bundle: OperationalModelBundle,
    score_threshold: float | None = None,
) -> pd.DataFrame:
    """Score rows with models fitted only on prior training data."""
    threshold = 0.0 if score_threshold is None else score_threshold
    rows: list[dict[str, Any]] = []
    grain = bundle.asset_grain
    ordered = features.sort_values([*grain, "observation_time", "sensor_event_id"])
    for keys, group in ordered.groupby(list(grain), sort=True):
        key = keys if isinstance(keys, tuple) else (keys,)
        model = bundle.if_models.get(key)
        matrix = _matrix(group, bundle.feature_columns)
        if model is None or len(matrix) < bundle.minimum_training_rows:
            status = "insufficient_history"
            raw_scores = np.zeros(len(group))
            flags = np.zeros(len(group), dtype=bool)
        else:
            raw_scores = -model.decision_function(matrix)
            status = "operational_scored"
            flags = raw_scores >= threshold if threshold > 0 else model.predict(matrix) == -1
        for sensor_event_id, raw_score, flag in zip(
            group["sensor_event_id"], raw_scores, flags, strict=True
        ):
            rows.append(
                {
                    "sensor_event_id": sensor_event_id,
                    "isolation_forest_score": float(raw_score),
                    "isolation_forest_threshold": threshold,
                    "isolation_forest_anomaly_flag": bool(flag),
                    "isolation_forest_status": status,
                    "scoring_regime": "operational",
                    "isolation_forest_score_interpretation": (
                        "relative_anomaly_score_not_probability"
                    ),
                }
            )
    return pd.DataFrame(rows)


def score_batch_diagnostic_isolation_forest(
    features: pd.DataFrame,
    *,
    settings: IndustrialFeatureSettings,
    contamination: float,
    random_seed: int,
    n_estimators: int = 50,
) -> pd.DataFrame:
    """TD-1 legacy regime: fit and score on the same partition (retrospective only)."""
    feature_cols = model_feature_columns(settings)
    grain = settings.asset_grain
    rows: list[dict[str, Any]] = []
    matrix_frame = _matrix(features, tuple(feature_cols), return_index=True)
    for _keys, group in features.groupby(list(grain), sort=True):
        group_matrix = matrix_frame.loc[group.index]
        status = "insufficient_history"
        raw_scores = np.zeros(len(group))
        flags = np.zeros(len(group), dtype=bool)
        if len(group) >= settings.minimum_warmup_observations:
            model = IsolationForest(
                n_estimators=n_estimators,
                contamination=contamination,
                random_state=random_seed,
            )
            model.fit(group_matrix)
            raw_scores = -model.decision_function(group_matrix)
            flags = model.predict(group_matrix) == -1
            status = "batch_diagnostic"
        max_abs = max(float(np.max(np.abs(raw_scores))), 0.000001)
        for sensor_event_id, raw_score, flag in zip(
            group["sensor_event_id"], raw_scores, flags, strict=True
        ):
            rows.append(
                {
                    "sensor_event_id": sensor_event_id,
                    "isolation_forest_score": float(raw_score),
                    "isolation_forest_anomaly_flag": bool(flag),
                    "isolation_forest_status": status,
                    "scoring_regime": "batch_diagnostic",
                    "isolation_forest_score_0_100": min(
                        100.0, abs(float(raw_score)) / max_abs * 100.0
                    ),
                    "isolation_forest_score_interpretation": (
                        "relative_anomaly_score_not_probability"
                    ),
                }
            )
    return pd.DataFrame(rows)


def build_operational_scores(
    feature_frame: pd.DataFrame,
    partition: ChronologicalPartitionMetadata,
    *,
    settings: IndustrialFeatureSettings,
    random_seed: int,
    contamination: float,
    n_estimators: int,
    initial_z_threshold: float,
    target_fpr: float,
) -> tuple[pd.DataFrame, OperationalModelBundle, RobustZScoreCalibration, float]:
    """Train on train, calibrate on calibration, score evaluation partition."""
    train = slice_partition(feature_frame, partition, "train")
    calibration = slice_partition(feature_frame, partition, "calibration")
    evaluation = slice_partition(feature_frame, partition, "evaluation")
    if_calibration = IsolationForestCalibration(
        score_threshold=0.0,
        contamination=contamination,
        n_estimators=n_estimators,
        random_seed=random_seed,
    )
    bundle = fit_operational_isolation_forest(train, settings=settings, calibration=if_calibration)
    z_calibration = calibrate_robust_z_threshold(
        calibration,
        settings=settings,
        initial_threshold=initial_z_threshold,
        target_false_positive_rate=target_fpr,
    )
    if_threshold = calibrate_isolation_forest_threshold(calibration, bundle)
    z_eval = score_operational_robust_z(
        evaluation,
        settings=settings,
        threshold=z_calibration.threshold,
    )
    if_eval = score_operational_isolation_forest(
        evaluation, bundle=bundle, score_threshold=if_threshold
    )
    if_eval = if_eval.drop(columns=["scoring_regime"], errors="ignore")
    merged = z_eval.merge(if_eval, on="sensor_event_id")
    merged["combined_operational_flag"] = (
        merged["robust_zscore_anomaly_flag"] | merged["isolation_forest_anomaly_flag"]
    )
    return merged, bundle, z_calibration, if_threshold


def _matrix(
    frame: pd.DataFrame,
    columns: tuple[str, ...],
    *,
    return_index: bool = False,
) -> Any:
    numeric = frame.loc[:, list(columns)].astype(float)
    filled = numeric.fillna(numeric.median(numeric_only=True)).fillna(0.0)
    if return_index:
        return filled
    return filled.to_numpy()

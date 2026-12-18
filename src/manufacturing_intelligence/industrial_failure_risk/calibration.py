"""Probability calibration on held-out calibration partition only."""

from __future__ import annotations

from typing import Any

import numpy as np
from sklearn.calibration import CalibratedClassifierCV  # type: ignore[import-untyped]
from sklearn.frozen import FrozenEstimator  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_failure_risk.definitions import MIN_CALIBRATION_SAMPLES
from manufacturing_intelligence.industrial_failure_risk.models import ModelBundle


def maybe_calibrate(
    bundle: ModelBundle,
    *,
    calibration_features: np.ndarray,
    calibration_labels: np.ndarray,
    method: str,
) -> dict[str, Any]:
    if bundle.status != "available" or bundle.pipeline is None:
        return {
            "status": "unavailable",
            "reason": "model_not_available",
            "calibrated_probabilities": False,
        }
    positives = int(np.sum(calibration_labels))
    negatives = int(len(calibration_labels) - positives)
    if len(calibration_labels) < MIN_CALIBRATION_SAMPLES or positives < 1 or negatives < 1:
        return {
            "status": "suppressed",
            "reason": "insufficient_calibration_support",
            "calibrated_probabilities": False,
            "calibration_sample_size": len(calibration_labels),
            "calibration_positive_count": positives,
        }
    base_estimator = bundle.pipeline
    frozen = FrozenEstimator(base_estimator)
    calibrated = CalibratedClassifierCV(frozen, method=method)
    calibrated.fit(calibration_features, calibration_labels)
    return {
        "status": "available",
        "reason": None,
        "calibrated_probabilities": True,
        "calibration_method": method,
        "calibration_sample_size": len(calibration_labels),
        "calibration_positive_count": positives,
        "calibrator": calibrated,
    }


def predict_calibrated(
    calibration_payload: dict[str, Any], matrix: np.ndarray
) -> np.ndarray | None:
    calibrator = calibration_payload.get("calibrator")
    if calibration_payload.get("status") != "available" or calibrator is None:
        return None
    probabilities = calibrator.predict_proba(matrix)
    if probabilities.shape[1] < 2:
        return np.zeros(len(matrix))
    return np.asarray(probabilities[:, 1], dtype=float)


def brier_score(y_true: np.ndarray, y_prob: np.ndarray) -> float:
    return float(np.mean((y_true.astype(float) - y_prob) ** 2))


def expected_calibration_error(
    y_true: np.ndarray, y_prob: np.ndarray, *, bins: int = 10
) -> float | None:
    if len(y_true) < bins:
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    total = 0.0
    weight_total = 0.0
    for index in range(bins):
        left, right = edges[index], edges[index + 1]
        mask = (y_prob >= left) & (y_prob < right if index < bins - 1 else y_prob <= right)
        count = int(np.sum(mask))
        if count == 0:
            continue
        accuracy = float(np.mean(y_true[mask]))
        confidence = float(np.mean(y_prob[mask]))
        total += count * abs(accuracy - confidence)
        weight_total += count
    if weight_total == 0:
        return None
    return total / weight_total


def reliability_bins(
    y_true: np.ndarray, y_prob: np.ndarray, *, bins: int = 10
) -> list[dict[str, float]] | None:
    if len(y_true) < bins:
        return None
    edges = np.linspace(0.0, 1.0, bins + 1)
    payload: list[dict[str, float]] = []
    for index in range(bins):
        left, right = edges[index], edges[index + 1]
        mask = (y_prob >= left) & (y_prob < right if index < bins - 1 else y_prob <= right)
        count = int(np.sum(mask))
        if count == 0:
            continue
        payload.append(
            {
                "bin_lower": float(left),
                "bin_upper": float(right),
                "mean_predicted": float(np.mean(y_prob[mask])),
                "empirical_positive_rate": float(np.mean(y_true[mask])),
                "count": float(count),
            }
        )
    return payload

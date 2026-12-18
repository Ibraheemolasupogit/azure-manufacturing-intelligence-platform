"""Failure-risk baselines without training leakage."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]


def majority_class_probability(train_labels: np.ndarray) -> float:
    positives = float(np.sum(train_labels))
    if positives == 0.0:
        return 0.0
    if positives == len(train_labels):
        return 1.0
    return float(np.mean(train_labels))


def score_majority_baseline(prob_positive: float, size: int) -> np.ndarray:
    return np.full(shape=size, fill_value=prob_positive, dtype=float)


def score_heuristic_point_in_time(frame: pd.DataFrame) -> np.ndarray:
    """Transparent heuristic using only allowlisted sensor feature columns."""
    threshold = pd.to_numeric(frame.get("threshold_span_position"), errors="coerce").fillna(0.0)
    deviation = (
        pd.to_numeric(frame.get("baseline_deviation_median"), errors="coerce")
        .fillna(0.0)
        .clip(lower=0.0)
    )
    degradation = pd.to_numeric(frame.get("degradation_index"), errors="coerce").fillna(0.0)
    rate = pd.to_numeric(frame.get("rate_of_change_1"), errors="coerce").fillna(0.0).clip(lower=0.0)
    raw = 0.35 * threshold + 0.25 * deviation + 0.25 * degradation + 0.15 * rate
    return np.asarray(raw.clip(lower=0.0, upper=1.0), dtype=float)


def baseline_metadata() -> dict[str, Any]:
    return {
        "majority": {
            "method": "training_prevalence",
            "comparable": True,
        },
        "heuristic_point_in_time": {
            "method": "threshold_deviation_degradation_blend",
            "comparable": True,
            "note": "Does not use M04 runtime/service hours (TD-M04-EXPOSURE).",
        },
    }

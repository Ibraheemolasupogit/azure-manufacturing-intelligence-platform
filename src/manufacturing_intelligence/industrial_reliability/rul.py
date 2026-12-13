"""Bounded survival-based RUL summaries without oracle leakage."""

from __future__ import annotations

from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_reliability.definitions import MIN_INDEPENDENT_ASSETS_RUL
from manufacturing_intelligence.industrial_reliability.kaplan_meier import kaplan_meier_estimate
from manufacturing_intelligence.industrial_reliability.weibull import (
    fit_weibull_right_censored,
    weibull_survival,
)


def conditional_rul_pilot(
    durations: np.ndarray,
    events: np.ndarray,
    *,
    landmark_hours: float,
    remaining_horizon_hours: float,
    confidence_level: float,
) -> dict[str, Any]:
    limitations: list[dict[str, str]] = []
    n = int(np.sum(np.isfinite(durations)))
    if n < MIN_INDEPENDENT_ASSETS_RUL:
        return {
            "status": "unavailable",
            "reason": "insufficient_independent_assets",
            "landmark_hours": landmark_hours,
            "limitations": limitations,
        }
    weibull = fit_weibull_right_censored(durations, events)
    if weibull.get("status") != "available":
        km = kaplan_meier_estimate(
            durations,
            events,
            confidence_level=confidence_level,
            rmst_horizon=landmark_hours + remaining_horizon_hours,
        )
        return {
            "status": "unavailable",
            "reason": "parametric_model_unavailable",
            "weibull_suppression": weibull,
            "km_reference_median_hours": km.get("median_survival_hours"),
            "landmark_hours": landmark_hours,
            "oracle_label_policy": "ground_truth_labels_not_used",
            "limitations": [
                {
                    "code": "model_estimated_only",
                    "message": "RUL uses fitted survival; oracle TTF labels excluded.",
                }
            ],
        }
    shape = float(weibull["shape"])
    scale = float(weibull["scale"])
    clean = durations.astype(float)
    event_mask = events.astype(int) == 1
    max_observed_event = float(np.max(clean[event_mask])) if np.any(event_mask) else 0.0
    max_observed_time = float(np.max(clean)) if clean.size else 0.0
    limitations.append(
        {
            "code": "retrospective_full_cohort_fit",
            "message": (
                "Conditional RUL uses Weibull parameters fit on the full cohort; "
                "not an operational point-in-time predictor with frozen history."
            ),
        }
    )
    if landmark_hours + remaining_horizon_hours > max_observed_event + 1e-6:
        limitations.append(
            {
                "code": "horizon_beyond_observed_failures",
                "message": (
                    f"Landmark+remaining ({landmark_hours + remaining_horizon_hours:.2f}h) "
                    f"extends beyond latest failure ({max_observed_event:.2f}h)."
                ),
            }
        )
    if landmark_hours + remaining_horizon_hours > max_observed_time + 1e-6:
        limitations.append(
            {
                "code": "horizon_beyond_cohort_followup",
                "message": ("Remaining-life horizon exceeds maximum follow-up time in cohort."),
            }
        )
    s_landmark = weibull_survival(landmark_hours, shape=shape, scale=scale)
    if s_landmark is None or s_landmark <= 0:
        return {
            "status": "unavailable",
            "reason": "survival_at_landmark_zero",
            "landmark_hours": landmark_hours,
        }
    horizons = [
        remaining_horizon_hours / 4.0,
        remaining_horizon_hours / 2.0,
        remaining_horizon_hours,
    ]
    conditional_survival = []
    for horizon in horizons:
        s_future = weibull_survival(landmark_hours + horizon, shape=shape, scale=scale) or 0.0
        conditional_survival.append(
            {
                "additional_hours": horizon,
                "conditional_survival": float(s_future / s_landmark),
            }
        )
    restricted_expected_remaining = _weibull_restricted_expected_remaining(
        landmark_hours, remaining_horizon_hours, shape=shape, scale=scale, s_landmark=s_landmark
    )
    return {
        "status": "available",
        "method": "weibull_conditional_survival",
        "landmark_hours": landmark_hours,
        "remaining_horizon_hours": remaining_horizon_hours,
        "conditional_survival": conditional_survival,
        "restricted_expected_remaining_life_hours": restricted_expected_remaining,
        "conditional_median_rul_hours": None,
        "conditional_median_note": "Not reported without numerical inversion safeguards.",
        "uncertainty": {
            "weibull_shape": shape,
            "weibull_scale": scale,
            "intervals_available": False,
            "reason": "fisher_information_not_implemented",
        },
        "oracle_label_policy": "ground_truth_labels_not_used",
        "predictive_performance_evaluated": False,
        "limitations": limitations,
    }


def _weibull_restricted_expected_remaining(
    landmark: float,
    horizon: float,
    *,
    shape: float,
    scale: float,
    s_landmark: float,
) -> float | None:
    if horizon <= 0 or s_landmark <= 0:
        return None
    steps = 40
    grid = np.linspace(0.0, horizon, steps + 1)
    total = 0.0
    for index in range(steps):
        u_left = grid[index]
        u_right = grid[index + 1]
        s_left = (weibull_survival(landmark + u_left, shape=shape, scale=scale) or 0.0) / s_landmark
        s_right = (
            weibull_survival(landmark + u_right, shape=shape, scale=scale) or 0.0
        ) / s_landmark
        total += 0.5 * (s_left + s_right) * (u_right - u_left)
    return float(total)

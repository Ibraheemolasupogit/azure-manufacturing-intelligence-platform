"""Nonparametric Kaplan-Meier reliability estimator."""

from __future__ import annotations

from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_reliability.definitions import DEFAULT_CONFIDENCE_LEVEL


def kaplan_meier_estimate(
    durations: np.ndarray,
    events: np.ndarray,
    *,
    confidence_level: float = DEFAULT_CONFIDENCE_LEVEL,
    rmst_horizon: float | None = None,
    survival_horizons: list[float] | None = None,
) -> dict[str, Any]:
    """KM survival with Greenwood uncertainty, RMST and median when identifiable."""
    clean_duration = durations.astype(float)
    clean_event = events.astype(int)
    mask = np.isfinite(clean_duration) & (clean_duration > 0)
    times = clean_duration[mask]
    event_flags = clean_event[mask]
    n = int(times.size)
    limitations: list[dict[str, str]] = []
    if n == 0:
        return {
            "status": "unavailable",
            "reason": "no_finite_positive_durations",
            "limitations": limitations,
        }
    order = np.argsort(times, kind="mergesort")
    times = times[order]
    event_flags = event_flags[order]
    unique_times = np.unique(times)
    risk_table: list[dict[str, Any]] = []
    survival_points: list[dict[str, Any]] = []
    survival = 1.0
    greenwood_sum = 0.0
    for time_value in unique_times:
        at_risk = int(np.sum(times >= time_value - 1e-12))
        deaths = int(np.sum((times == time_value) & (event_flags == 1)))
        censored = int(np.sum((times == time_value) & (event_flags == 0)))
        if deaths > 0:
            if at_risk <= 0:
                limitations.append(
                    {"code": "invalid_risk_set", "message": "Non-positive risk set at event time."}
                )
                break
            greenwood_sum += deaths / (at_risk * (at_risk - deaths)) if at_risk > deaths else 0.0
            survival *= 1.0 - deaths / at_risk
        risk_table.append(
            {
                "time_hours": float(time_value),
                "at_risk": at_risk,
                "events": deaths,
                "censored": censored,
            }
        )
        if deaths > 0:
            variance = (survival**2) * greenwood_sum if greenwood_sum > 0 else 0.0
            se = float(np.sqrt(max(variance, 0.0)))
            z = _z_score(confidence_level)
            lower = max(0.0, survival - z * se)
            upper = min(1.0, survival + z * se)
            survival_points.append(
                {
                    "time_hours": float(time_value),
                    "survival": float(survival),
                    "greenwood_se": se,
                    "ci_lower": lower,
                    "ci_upper": upper,
                }
            )
    event_count = int(np.sum(event_flags == 1))
    if event_count == 0:
        limitations.append({"code": "no_events", "message": "No failure events in cohort."})
    median = _median_survival(survival_points)
    if median is None:
        limitations.append(
            {"code": "median_not_identifiable", "message": "Survival did not cross 0.5."}
        )
    tau = rmst_horizon
    if tau is None:
        tau = float(np.max(times))
    rmst = _rmst_from_step(survival_points, tau)
    horizon_estimates = []
    if survival_horizons:
        for horizon in survival_horizons:
            horizon_estimates.append(
                {
                    "horizon_hours": horizon,
                    "survival": _survival_at_time(survival_points, horizon),
                }
            )
    return {
        "status": "available",
        "method": "kaplan_meier",
        "confidence_level": confidence_level,
        "sample_size": n,
        "event_count": event_count,
        "censored_count": int(np.sum(event_flags == 0)),
        "risk_table": risk_table,
        "survival_curve": survival_points,
        "median_survival_hours": median,
        "rmst_hours": rmst,
        "rmst_horizon_hours": tau,
        "survival_at_horizons": horizon_estimates,
        "limitations": limitations,
    }


def _median_survival(points: list[dict[str, Any]]) -> float | None:
    for point in points:
        if point["survival"] <= 0.5:
            return float(point["time_hours"])
    return None


def _survival_at_time(points: list[dict[str, Any]], time_hours: float) -> float | None:
    if not points:
        return None
    survival = 1.0
    for point in points:
        if point["time_hours"] <= time_hours:
            survival = float(point["survival"])
        else:
            break
    return survival


def _rmst_from_step(points: list[dict[str, Any]], horizon: float) -> float | None:
    if horizon <= 0:
        return None
    if not points:
        return float(horizon)
    times = [0.0, *[float(item["time_hours"]) for item in points]]
    surv = [1.0, *[float(item["survival"]) for item in points]]
    total = 0.0
    for index in range(len(times) - 1):
        left = times[index]
        right = min(times[index + 1], horizon)
        if right <= left:
            continue
        total += surv[index] * (right - left)
        if times[index + 1] >= horizon:
            break
    if times[-1] < horizon:
        total += surv[-1] * (horizon - times[-1])
    return float(total)


def _z_score(confidence_level: float) -> float:
    from scipy import stats  # type: ignore[import-untyped]

    tail = (1.0 - confidence_level) / 2.0
    return float(stats.norm.ppf(1.0 - tail))

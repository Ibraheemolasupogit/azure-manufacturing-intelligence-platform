"""Parametric Weibull reliability pilot with right censoring."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import optimize  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_reliability.definitions import (
    MIN_COHORT_ASSETS_WEIBULL,
    MIN_FAILURES_WEIBULL,
)


def fit_weibull_right_censored(
    durations: np.ndarray,
    events: np.ndarray,
) -> dict[str, Any]:
    times = durations.astype(float)
    failed = events.astype(int)
    mask = np.isfinite(times) & (times > 0)
    times = times[mask]
    failed = failed[mask]
    n = int(times.size)
    event_count = int(np.sum(failed == 1))
    limitations: list[dict[str, str]] = []
    if n < MIN_COHORT_ASSETS_WEIBULL:
        return _suppressed(
            "insufficient_independent_assets",
            f"Need at least {MIN_COHORT_ASSETS_WEIBULL} assets; observed {n}.",
            n,
            event_count,
        )
    if event_count < MIN_FAILURES_WEIBULL:
        return _suppressed(
            "insufficient_failure_events",
            f"Need at least {MIN_FAILURES_WEIBULL} failures; observed {event_count}.",
            n,
            event_count,
        )

    def neg_log_likelihood(params: np.ndarray) -> float:
        shape = float(params[0])
        scale = float(params[1])
        if shape <= 0 or scale <= 0:
            return np.inf
        term = (times / scale) ** shape
        ll = np.sum(failed * (np.log(shape) - shape * np.log(scale) + (shape - 1) * np.log(times)))
        ll += np.sum(-term)
        return float(-ll)

    result = optimize.minimize(
        neg_log_likelihood,
        x0=np.array([1.5, float(np.median(times))]),
        bounds=[(1e-3, 20.0), (1e-3, None)],
        method="L-BFGS-B",
    )
    if not result.success:
        return _suppressed(
            "optimizer_did_not_converge",
            str(result.message),
            n,
            event_count,
            extra={"optimizer_status": int(result.status)},
        )
    shape = float(result.x[0])
    scale = float(result.x[1])
    limitations.extend(
        [
            {
                "code": "retrospective_full_cohort_fit",
                "message": (
                    "Parameters are MLE on the full cohort simultaneously; "
                    "not a held-out predictive evaluation."
                ),
            },
            {
                "code": "parameter_uncertainty_unavailable",
                "message": "Asymptotic Fisher-information intervals are not implemented.",
            },
        ]
    )
    if event_count < 5 or n < 10:
        limitations.append(
            {
                "code": "exploratory_small_sample",
                "message": (
                    f"Only {event_count} failure(s) across {n} assets; "
                    "treat shape/scale as exploratory descriptive fits."
                ),
            }
        )
    max_time = float(np.max(times))
    if scale > 2.0 * max_time:
        limitations.append(
            {
                "code": "scale_beyond_observed_support",
                "message": (
                    f"Fitted scale ({scale:.2f}h) exceeds observed times "
                    f"(max {max_time:.2f}h); tail extrapolation unsupported."
                ),
            }
        )
    return {
        "status": "available",
        "method": "weibull_mle_right_censored",
        "fitting_mode": "retrospective_full_cohort_mle",
        "sample_size": n,
        "event_count": event_count,
        "shape": shape,
        "scale": scale,
        "parameter_uncertainty": None,
        "parameter_uncertainty_reason": "fisher_information_not_implemented",
        "neg_log_likelihood": float(result.fun),
        "optimizer_success": bool(result.success),
        "hazard_note": "Increasing hazard when shape>1; decreasing when shape<1.",
        "limitations": limitations,
    }


def weibull_survival(time_hours: float, *, shape: float, scale: float) -> float | None:
    if time_hours < 0 or shape <= 0 or scale <= 0:
        return None
    return float(np.exp(-((time_hours / scale) ** shape)))


def _suppressed(
    code: str,
    message: str,
    n: int,
    event_count: int,
    *,
    extra: dict[str, Any] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": "suppressed",
        "reason_code": code,
        "message": message,
        "sample_size": n,
        "event_count": event_count,
        "shape": None,
        "scale": None,
        "limitations": [{"code": code, "message": message}],
    }
    if extra:
        payload.update(extra)
    return payload

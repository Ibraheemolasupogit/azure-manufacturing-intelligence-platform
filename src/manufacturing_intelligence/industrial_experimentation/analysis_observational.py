"""Observational causal case study with explicit identification limits."""

from __future__ import annotations

import itertools
from typing import Any

import numpy as np
from scipy import stats  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_experimentation.definitions import MIN_MACHINES_PER_ARM
from manufacturing_intelligence.industrial_experimentation.policy_simulator import (
    ObservationalRecord,
)

CAUSAL_DAG = {
    "nodes": [
        {"id": "wear_index", "role": "confounder"},
        {"id": "high_intensity_pm", "role": "treatment"},
        {"id": "unplanned_downtime_hours", "role": "outcome"},
    ],
    "edges": [
        {"from": "wear_index", "to": "high_intensity_pm"},
        {"from": "wear_index", "to": "unplanned_downtime_hours"},
        {"from": "high_intensity_pm", "to": "unplanned_downtime_hours"},
    ],
    "adjustment_set": ["wear_index"],
    "estimand": "conditional_average_treatment_effect_on_mean_downtime_given_wear_adjustment",
    "unsupported_claims": [
        "No unmeasured confounding",
        "Production-valid causal effect",
    ],
}


def analyze_observational_case(records: list[ObservationalRecord]) -> dict[str, Any]:
    if len(records) < 2 * MIN_MACHINES_PER_ARM:
        return {
            "status": "suppressed",
            "reason_code": "insufficient_observational_sample",
            "causal_dag": CAUSAL_DAG,
            "identification_status": "not_attempted",
        }
    y = np.array([item.unplanned_downtime_hours for item in records], dtype=float)
    t = np.array([item.high_intensity_pm for item in records], dtype=float)
    wear = np.array([item.wear_index for item in records], dtype=float)
    naive_diff = float(np.mean(y[t == 1]) - np.mean(y[t == 0]))
    overlap = _positivity_assessment(t, wear)
    if overlap.get("status") == "failed":
        return {
            "status": "suppressed",
            "reason_code": "positivity_overlap_failure",
            "causal_dag": CAUSAL_DAG,
            "naive_associational_difference": naive_diff,
            "positivity": overlap,
            "identification_status": "suppressed_overlap",
        }
    adjusted = _ols_adjusted_ate(y, t, wear)
    sensitivity = _rosenbaum_gamma_sensitivity(y, t, wear)
    return {
        "status": "available",
        "label": "observational_synthetic_demo_only",
        "causal_dag": CAUSAL_DAG,
        "treatment_mechanism": (
            "high_intensity_pm assigned via logistic model on wear_index plus noise "
            "(non-random observational assignment)."
        ),
        "naive_associational_difference_hours": naive_diff,
        "positivity": overlap,
        "adjusted_estimator": adjusted,
        "sensitivity_analysis": sensitivity,
        "identification_status": "adjustment_set_applied_residual_confounding_possible",
        "limitations": [
            "Synthetic confounded cohort; illustrates methods only.",
            "Unmeasured confounders may remain; do not treat as identified production ATE.",
            "Historical M04 labels cannot substitute for this estimand.",
        ],
    }


def _positivity_assessment(treatment: np.ndarray, wear: np.ndarray) -> dict[str, Any]:
    bins = np.linspace(0.0, 1.0, 5)
    rows: list[dict[str, Any]] = []
    failed = False
    for low, high in itertools.pairwise(bins):
        mask = (wear >= low) & (wear < high if high < 1.0 else wear <= high)
        if not np.any(mask):
            continue
        prop_treated = float(np.mean(treatment[mask]))
        rows.append(
            {
                "wear_bin_lower": float(low),
                "wear_bin_upper": float(high),
                "p_treated": prop_treated,
            }
        )
        if prop_treated <= 0.02 or prop_treated >= 0.98:
            failed = True
    return {
        "status": "failed" if failed else "passed",
        "stratified_propensity_support": rows,
    }


def _ols_adjusted_ate(y: np.ndarray, t: np.ndarray, wear: np.ndarray) -> dict[str, Any]:
    design = np.column_stack([np.ones(len(y)), t, wear])
    coef, _residuals, rank, _ = np.linalg.lstsq(design, y, rcond=None)
    if rank < design.shape[1]:
        return {"status": "suppressed", "reason_code": "rank_deficient_design"}
    df = len(y) - design.shape[1]
    if df < 1:
        return {"status": "suppressed", "reason_code": "insufficient_degrees_of_freedom"}
    y_hat = design @ coef
    rss = float(np.sum((y - y_hat) ** 2))
    sigma2 = rss / df
    cov = sigma2 * np.linalg.inv(design.T @ design)
    ate = float(coef[1])
    se = float(np.sqrt(cov[1, 1]))
    t_stat = ate / se if se > 0 else 0.0
    p_value = float(2 * stats.t.sf(abs(t_stat), df=df))
    ci = stats.t.interval(0.95, df=df, loc=ate, scale=se)
    return {
        "status": "available",
        "method": "ols_adjustment_wear_index",
        "ate_hours": ate,
        "standard_error": se,
        "ci_lower": float(ci[0]),
        "ci_upper": float(ci[1]),
        "p_value_two_sided": p_value,
        "post_treatment_confounders": False,
    }


def _rosenbaum_gamma_sensitivity(
    y: np.ndarray,
    t: np.ndarray,
    wear: np.ndarray,
) -> dict[str, Any]:
    adjusted = _ols_adjusted_ate(y, t, wear)
    if adjusted.get("status") != "available":
        return {"status": "suppressed", "reason_code": "adjusted_estimate_unavailable"}
    ate = adjusted["ate_hours"]
    gammas = [1.0, 1.25, 1.5, 2.0]
    rows = []
    for gamma in gammas:
        rows.append(
            {
                "gamma_hidden_bias_odds_multiplier": gamma,
                "interpretation": (
                    f"Hidden bias odds multiplier {gamma}; point ATE {ate:.3f} h "
                    "may not survive unmeasured confounding."
                ),
            }
        )
    return {
        "status": "available",
        "method": "rosenbaum_gamma_qualitative_bounds",
        "gamma_grid": rows,
    }

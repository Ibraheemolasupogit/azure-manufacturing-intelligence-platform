"""Randomized experiment analysis at machine grain."""

from __future__ import annotations

from typing import Any

import numpy as np
from scipy import stats  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_experimentation.config import (
    IndustrialExperimentationConfig,
    SuccessCriteria,
)
from manufacturing_intelligence.industrial_experimentation.definitions import (
    MIN_MACHINES_PER_ARM,
    PRIMARY_ESTIMAND_RCT,
    RECOMMENDED_MACHINES_PER_ARM,
    TREATMENT_CONTROL,
    TREATMENT_INTERVENTION,
)
from manufacturing_intelligence.industrial_experimentation.policy_simulator import MachineOutcome


def analyze_rct(
    outcomes: list[MachineOutcome],
    config: IndustrialExperimentationConfig,
) -> dict[str, Any]:
    control = _arm_values(outcomes, TREATMENT_CONTROL, "unplanned_downtime_hours")
    intervention = _arm_values(outcomes, TREATMENT_INTERVENTION, "unplanned_downtime_hours")
    cost_control = _arm_values(outcomes, TREATMENT_CONTROL, "maintenance_cost_currency")
    cost_intervention = _arm_values(outcomes, TREATMENT_INTERVENTION, "maintenance_cost_currency")

    primary = _difference_in_means(
        intervention,
        control,
        confidence_level=config.confidence_level,
        estimand=PRIMARY_ESTIMAND_RCT,
        outcome_label="unplanned_downtime_hours",
    )
    cost_effect = _difference_in_means(
        cost_intervention,
        cost_control,
        confidence_level=config.confidence_level,
        estimand="mean_difference_total_maintenance_cost_currency",
        outcome_label="maintenance_cost_currency",
    )
    permutation = _permutation_mean_difference(
        intervention,
        control,
        replicates=config.permutation_replicates,
        random_seed=config.random_seed + 3,
    )
    power = _power_and_mde(
        control,
        intervention,
        alpha=1.0 - config.confidence_level,
    )
    guardrails = _evaluate_guardrails(outcomes, config.success_criteria)
    decision = _experiment_decision(primary, cost_effect, guardrails, config.success_criteria)
    limitations = _limitations(control, intervention)
    return {
        "status": "available" if not limitations.get("suppressed") else "suppressed",
        "analysis_population": "all_randomized_machines_intent_to_treat",
        "primary_outcome": primary,
        "secondary_outcome_cost": cost_effect,
        "effect_size_cohens_d_primary": _cohens_d(intervention, control),
        "permutation_inference": permutation,
        "power_analysis": power,
        "guardrails": guardrails,
        "predefined_decision": decision,
        "limitations": limitations["messages"],
    }


def _arm_values(
    outcomes: list[MachineOutcome],
    arm: str,
    field: str,
) -> np.ndarray:
    values = [float(getattr(item, field)) for item in outcomes if item.treatment_arm == arm]
    return np.array(values, dtype=float)


def _difference_in_means(
    treatment: np.ndarray,
    control: np.ndarray,
    *,
    confidence_level: float,
    estimand: str,
    outcome_label: str,
) -> dict[str, Any]:
    n_t = int(treatment.size)
    n_c = int(control.size)
    if n_t < MIN_MACHINES_PER_ARM or n_c < MIN_MACHINES_PER_ARM:
        return {
            "estimand": estimand,
            "outcome_label": outcome_label,
            "status": "suppressed",
            "reason_code": "insufficient_independent_units_per_arm",
            "n_treatment": n_t,
            "n_control": n_c,
        }
    mean_t = float(np.mean(treatment))
    mean_c = float(np.mean(control))
    diff = mean_t - mean_c
    pooled_se = float(np.sqrt(np.var(treatment, ddof=1) / n_t + np.var(control, ddof=1) / n_c))
    if pooled_se == 0:
        ci = (diff, diff)
        p_value = 1.0
    else:
        dof = n_t + n_c - 2
        t_stat = diff / pooled_se
        p_value = float(2 * stats.t.sf(abs(t_stat), df=dof))
        interval = stats.t.interval(confidence_level, df=dof, loc=diff, scale=pooled_se)
        ci = (float(interval[0]), float(interval[1]))
    return {
        "estimand": estimand,
        "outcome_label": outcome_label,
        "status": "available",
        "n_treatment": n_t,
        "n_control": n_c,
        "mean_treatment": mean_t,
        "mean_control": mean_c,
        "mean_difference_treatment_minus_control": diff,
        "confidence_level": confidence_level,
        "ci_lower": ci[0],
        "ci_upper": ci[1],
        "p_value_two_sided": p_value,
        "sign_convention": "positive_difference_increases_outcome_vs_control",
    }


def _cohens_d(treatment: np.ndarray, control: np.ndarray) -> dict[str, Any]:
    if treatment.size < MIN_MACHINES_PER_ARM or control.size < MIN_MACHINES_PER_ARM:
        return {"status": "suppressed", "reason_code": "insufficient_sample"}
    var_t = float(np.var(treatment, ddof=1))
    var_c = float(np.var(control, ddof=1))
    n_t = treatment.size
    n_c = control.size
    pooled = ((n_t - 1) * var_t + (n_c - 1) * var_c) / max(n_t + n_c - 2, 1)
    if pooled <= 0:
        return {"status": "suppressed", "reason_code": "zero_variance"}
    d = (float(np.mean(treatment)) - float(np.mean(control))) / float(np.sqrt(pooled))
    return {"status": "available", "cohens_d": d}


def _permutation_mean_difference(
    treatment: np.ndarray,
    control: np.ndarray,
    *,
    replicates: int,
    random_seed: int,
) -> dict[str, Any]:
    if treatment.size < MIN_MACHINES_PER_ARM or control.size < MIN_MACHINES_PER_ARM:
        return {"status": "suppressed", "reason_code": "insufficient_sample"}
    combined = np.concatenate([treatment, control])
    n_t = treatment.size
    observed = float(np.mean(treatment) - np.mean(control))
    rng = np.random.default_rng(random_seed)
    count = 0
    for _ in range(replicates):
        perm = rng.permutation(combined)
        diff = float(np.mean(perm[:n_t]) - np.mean(perm[n_t:]))
        if abs(diff) >= abs(observed):
            count += 1
    p_value = (count + 1) / (replicates + 1)
    return {
        "status": "available",
        "method": "two_sided_permutation_test_on_machine_means",
        "replicates": replicates,
        "observed_mean_difference": observed,
        "p_value": p_value,
    }


def _power_and_mde(
    control: np.ndarray,
    treatment: np.ndarray,
    *,
    alpha: float,
) -> dict[str, Any]:
    n_c = int(control.size)
    n_t = int(treatment.size)
    if n_c < MIN_MACHINES_PER_ARM or n_t < MIN_MACHINES_PER_ARM:
        return {"status": "suppressed", "reason_code": "insufficient_sample"}
    pooled_var = (
        (n_c - 1) * float(np.var(control, ddof=1)) + (n_t - 1) * float(np.var(treatment, ddof=1))
    ) / max(n_c + n_t - 2, 1)
    if pooled_var <= 0:
        return {"status": "suppressed", "reason_code": "zero_variance"}
    z_alpha = float(stats.norm.ppf(1 - alpha / 2))
    z_beta_80 = 0.84
    mde = (z_alpha + z_beta_80) * float(np.sqrt(pooled_var * (1 / n_c + 1 / n_t)))
    observed = abs(float(np.mean(treatment) - np.mean(control)))
    return {
        "status": "available",
        "alpha_two_sided": alpha,
        "target_power": 0.8,
        "minimum_detectable_effect_absolute": mde,
        "observed_absolute_effect": observed,
        "detected_at_80_power": observed >= mde,
    }


def _evaluate_guardrails(
    outcomes: list[MachineOutcome],
    criteria: SuccessCriteria,
) -> dict[str, Any]:
    min_availability = min(item.availability_ratio for item in outcomes)
    intervention_availability = [
        item.availability_ratio for item in outcomes if item.treatment_arm == TREATMENT_INTERVENTION
    ]
    return {
        "min_availability_ratio_any_machine": min_availability,
        "min_availability_intervention_arm": (
            float(min(intervention_availability)) if intervention_availability else None
        ),
        "availability_guardrail_met": min_availability >= criteria.min_availability_ratio_guardrail,
    }


def _experiment_decision(
    primary: dict[str, Any],
    cost: dict[str, Any],
    guardrails: dict[str, Any],
    criteria: SuccessCriteria,
) -> dict[str, Any]:
    if primary.get("status") != "available" or cost.get("status") != "available":
        return {"verdict": "suppressed", "reason": "primary_or_cost_analysis_suppressed"}
    diff = float(primary["mean_difference_treatment_minus_control"])
    cost_ratio = float(cost["mean_treatment"]) / max(float(cost["mean_control"]), 1e-9)
    success = (
        diff < 0
        and cost_ratio <= criteria.max_cost_ratio_intervention_over_control
        and guardrails.get("availability_guardrail_met") is True
    )
    failure = diff > criteria.max_primary_arm_mean_increase_hours
    if success:
        verdict = "success_per_prespecified_criteria"
    elif failure:
        verdict = "failure_primary_harm"
    else:
        verdict = "inconclusive_or_tradeoff"
    return {
        "verdict": verdict,
        "primary_mean_difference_hours": diff,
        "cost_ratio_intervention_over_control": cost_ratio,
        "criteria": {
            "max_cost_ratio": criteria.max_cost_ratio_intervention_over_control,
            "max_primary_increase_hours": criteria.max_primary_arm_mean_increase_hours,
        },
    }


def _limitations(control: np.ndarray, intervention: np.ndarray) -> dict[str, Any]:
    messages: list[str] = []
    suppressed = False
    if control.size < MIN_MACHINES_PER_ARM or intervention.size < MIN_MACHINES_PER_ARM:
        suppressed = True
        messages.append(
            f"Fewer than {MIN_MACHINES_PER_ARM} machines per arm; inferential suppression."
        )
    if (
        control.size < RECOMMENDED_MACHINES_PER_ARM
        or intervention.size < RECOMMENDED_MACHINES_PER_ARM
    ):
        messages.append(
            f"Sample below recommended {RECOMMENDED_MACHINES_PER_ARM} machines per arm."
        )
    return {"suppressed": suppressed, "messages": messages}


def verify_no_treatment_leakage(outcomes: list[MachineOutcome]) -> None:
    """Assigned arm must match manifest arm; adherence is separate."""
    for item in outcomes:
        if item.assigned_policy not in {TREATMENT_CONTROL, TREATMENT_INTERVENTION}:
            raise ValueError(f"Invalid assigned policy for {item.machine_id}")
        if item.treatment_arm != item.assigned_policy:
            raise ValueError(f"Treatment leakage for {item.machine_id}")

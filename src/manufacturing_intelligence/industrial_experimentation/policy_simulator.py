"""Versioned synthetic maintenance-policy counterfactual simulator (not M04 generator)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_experimentation.config import (
    IndustrialExperimentationConfig,
    PolicyParameters,
)
from manufacturing_intelligence.industrial_experimentation.definitions import (
    TREATMENT_CONTROL,
    TREATMENT_INTERVENTION,
)
from manufacturing_intelligence.industrial_experimentation.randomization import AssignmentRow


@dataclass(frozen=True)
class MachineOutcome:
    machine_id: str
    cluster_id: str
    treatment_arm: str
    assigned_policy: str
    adhered_policy: str
    operating_hours_observed: float
    unplanned_downtime_hours: float
    planned_maintenance_hours: float
    maintenance_cost_currency: float
    unplanned_failure_count: int
    pm_visit_count: int
    availability_ratio: float
    censored_at_horizon: bool


def simulate_policy_outcomes(
    config: IndustrialExperimentationConfig,
    assignments: list[AssignmentRow],
) -> list[MachineOutcome]:
    rng = np.random.default_rng(config.random_seed + 17)
    horizon = config.experiment_horizon_operating_hours
    outcomes: list[MachineOutcome] = []
    for row in assignments:
        policy = (
            config.intervention_policy
            if row.treatment_arm == TREATMENT_INTERVENTION
            else config.baseline_policy
        )
        adhered = row.treatment_arm
        non_adherent = (
            row.treatment_arm == TREATMENT_INTERVENTION
            and rng.random() > config.adherence_rate_intervention
        )
        if non_adherent:
            adhered = TREATMENT_CONTROL
            policy = config.baseline_policy
        outcome = _simulate_machine_horizon(
            rng,
            row,
            policy,
            horizon,
            assigned_arm=row.treatment_arm,
            adhered_arm=adhered,
        )
        outcomes.append(outcome)
    return outcomes


def _simulate_machine_horizon(
    rng: np.random.Generator,
    assignment: AssignmentRow,
    policy: PolicyParameters,
    horizon: float,
    *,
    assigned_arm: str,
    adhered_arm: str,
) -> MachineOutcome:
    operating = 0.0
    unplanned_down = 0.0
    planned_down = 0.0
    cost = 0.0
    failures = 0
    pm_visits = 0
    hours_since_pm = 0.0
    while operating < horizon:
        remaining = horizon - operating
        step = min(policy.pm_interval_operating_hours - hours_since_pm, remaining, 50.0)
        if step <= 0:
            pm_visits += 1
            planned_down += policy.pm_visit_duration_hours
            cost += policy.pm_visit_cost_currency
            hours_since_pm = 0.0
            step = min(10.0, horizon - operating)
        rate = policy.failure_events_per_1000_operating_hours / 1000.0
        fail_prob = 1.0 - np.exp(-rate * step)
        if rng.random() < fail_prob:
            failures += 1
            downtime = float(
                rng.lognormal(
                    mean=np.log(max(policy.mean_unplanned_downtime_hours_per_failure, 0.25)),
                    sigma=0.35,
                )
            )
            unplanned_down += downtime
            cost += policy.failure_repair_cost_currency
            hours_since_pm = 0.0
        operating += step
        hours_since_pm += step
    total_down = unplanned_down + planned_down
    availability = max(0.0, (horizon - total_down) / horizon) if horizon > 0 else 0.0
    return MachineOutcome(
        machine_id=assignment.machine_id,
        cluster_id=assignment.cluster_id,
        treatment_arm=assignment.treatment_arm,
        assigned_policy=assigned_arm,
        adhered_policy=adhered_arm,
        operating_hours_observed=horizon,
        unplanned_downtime_hours=unplanned_down,
        planned_maintenance_hours=planned_down,
        maintenance_cost_currency=cost,
        unplanned_failure_count=failures,
        pm_visit_count=pm_visits,
        availability_ratio=availability,
        censored_at_horizon=True,
    )


def write_outcomes_jsonl(path: Path, outcomes: list[MachineOutcome]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for item in outcomes:
            handle.write(json.dumps(asdict(item), sort_keys=True))
            handle.write("\n")


def write_simulator_assumptions(path: Path, config: IndustrialExperimentationConfig) -> None:
    payload: dict[str, Any] = {
        "simulator_id": "m12_maintenance_policy_counterfactual_v1",
        "synthetic_only": True,
        "does_not_modify_m04_generator": True,
        "exposure_denominator": "simulated_operating_hours_not_m04_operational_exposure_hours",
        "experimental_unit": "machine_id",
        "horizon_operating_hours": config.experiment_horizon_operating_hours,
        "random_seed": config.random_seed,
        "adherence_rate_intervention": config.adherence_rate_intervention,
        "baseline_policy": asdict(config.baseline_policy),
        "intervention_policy": asdict(config.intervention_policy),
        "assumptions": [
            "Independent machine trajectories conditional on assigned policy parameters.",
            "Failure counts follow piecewise-constant hazard over operating hours.",
            (
                "Preventive visits reset wear proxy; non-adherence reverts to "
                "baseline policy parameters."
            ),
            "No spatial spillover between machines.",
        ],
        "limitations": [
            "Simulator parameters are not calibrated to tracked M04 portfolios.",
            "Does not prove real factory causal effects.",
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


@dataclass(frozen=True)
class ObservationalRecord:
    machine_id: str
    wear_index: float
    high_intensity_pm: int
    unplanned_downtime_hours: float
    maintenance_cost_currency: float


def simulate_observational_cohort(
    config: IndustrialExperimentationConfig,
) -> list[ObservationalRecord]:
    """Confounded observational demo: higher wear increases PM intensity and downtime."""
    rng = np.random.default_rng(config.random_seed + 91)
    records: list[ObservationalRecord] = []
    horizon = config.experiment_horizon_operating_hours
    for index in range(config.observational_machine_count):
        wear = float(rng.beta(2.5, 2.5))
        logit = -0.5 + 1.8 * wear + rng.normal(0, 0.25)
        prob_high_pm = 1.0 / (1.0 + np.exp(-logit))
        high_pm = int(rng.random() < prob_high_pm)
        policy = config.intervention_policy if high_pm else config.baseline_policy
        hazard_multiplier = 1.0 + 1.2 * wear
        adjusted = PolicyParameters(
            pm_interval_operating_hours=policy.pm_interval_operating_hours,
            failure_events_per_1000_operating_hours=policy.failure_events_per_1000_operating_hours
            * hazard_multiplier,
            mean_unplanned_downtime_hours_per_failure=policy.mean_unplanned_downtime_hours_per_failure,
            pm_visit_duration_hours=policy.pm_visit_duration_hours,
            pm_visit_cost_currency=policy.pm_visit_cost_currency,
            failure_repair_cost_currency=policy.failure_repair_cost_currency,
        )
        assignment = AssignmentRow(
            machine_id=f"MACH-OBS-{index:04d}",
            cluster_id="LINE-OBS-00",
            treatment_arm=TREATMENT_INTERVENTION if high_pm else TREATMENT_CONTROL,
            randomization_unit="observational_non_random",
            assignment_seed=config.random_seed,
            allocation_probability_intervention=prob_high_pm,
        )
        outcome = _simulate_machine_horizon(
            rng,
            assignment,
            adjusted,
            horizon,
            assigned_arm=assignment.treatment_arm,
            adhered_arm=assignment.treatment_arm,
        )
        records.append(
            ObservationalRecord(
                machine_id=outcome.machine_id,
                wear_index=wear,
                high_intensity_pm=high_pm,
                unplanned_downtime_hours=outcome.unplanned_downtime_hours,
                maintenance_cost_currency=outcome.maintenance_cost_currency,
            )
        )
    return records

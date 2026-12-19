"""Configuration for industrial experimentation runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path


@dataclass(frozen=True)
class PolicyParameters:
    pm_interval_operating_hours: float
    failure_events_per_1000_operating_hours: float
    mean_unplanned_downtime_hours_per_failure: float
    pm_visit_duration_hours: float
    pm_visit_cost_currency: float
    failure_repair_cost_currency: float


@dataclass(frozen=True)
class SuccessCriteria:
    max_primary_arm_mean_increase_hours: float
    max_cost_ratio_intervention_over_control: float
    min_availability_ratio_guardrail: float


@dataclass(frozen=True)
class ExperimentationPaths:
    output_directory: Path
    m04_reliability_observations_path: Path | None
    overwrite: bool


@dataclass(frozen=True)
class IndustrialExperimentationConfig:
    profile_version: str
    random_seed: int
    machine_count: int
    machines_per_cluster: int
    experiment_horizon_operating_hours: float
    adherence_rate_intervention: float
    confidence_level: float
    permutation_replicates: int
    baseline_policy: PolicyParameters
    intervention_policy: PolicyParameters
    success_criteria: SuccessCriteria
    run_observational_case_study: bool
    observational_machine_count: int
    write_markdown_report: bool
    paths: ExperimentationPaths


def load_industrial_experimentation_config(
    path: Path | None = None,
) -> IndustrialExperimentationConfig:
    config_path = path or (project_root() / "configs" / "industrial_experimentation_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("industrial_experimentation")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an industrial_experimentation section")
    return IndustrialExperimentationConfig(
        profile_version=str(section["profile_version"]),
        random_seed=int(section["random_seed"]),
        machine_count=int(section["machine_count"]),
        machines_per_cluster=int(section.get("machines_per_cluster", 1)),
        experiment_horizon_operating_hours=float(section["experiment_horizon_operating_hours"]),
        adherence_rate_intervention=float(section.get("adherence_rate_intervention", 1.0)),
        confidence_level=float(section.get("confidence_level", 0.95)),
        permutation_replicates=int(section.get("permutation_replicates", 4999)),
        baseline_policy=_load_policy(section["baseline_policy"]),
        intervention_policy=_load_policy(section["intervention_policy"]),
        success_criteria=_load_success_criteria(section.get("success_criteria", {})),
        run_observational_case_study=bool(section.get("run_observational_case_study", True)),
        observational_machine_count=int(section.get("observational_machine_count", 40)),
        write_markdown_report=bool(section.get("write_markdown_report", True)),
        paths=ExperimentationPaths(
            output_directory=resolve_project_path(str(section["output_directory"])),
            m04_reliability_observations_path=_optional_path(
                section.get("m04_reliability_observations_path")
            ),
            overwrite=bool(section.get("overwrite", False)),
        ),
    )


def _load_policy(raw: Any) -> PolicyParameters:
    if not isinstance(raw, dict):
        raise ConfigurationError("policy sections must be mappings")
    return PolicyParameters(
        pm_interval_operating_hours=float(raw["pm_interval_operating_hours"]),
        failure_events_per_1000_operating_hours=float(
            raw["failure_events_per_1000_operating_hours"]
        ),
        mean_unplanned_downtime_hours_per_failure=float(
            raw["mean_unplanned_downtime_hours_per_failure"]
        ),
        pm_visit_duration_hours=float(raw["pm_visit_duration_hours"]),
        pm_visit_cost_currency=float(raw["pm_visit_cost_currency"]),
        failure_repair_cost_currency=float(raw["failure_repair_cost_currency"]),
    )


def _load_success_criteria(raw: Any) -> SuccessCriteria:
    if not isinstance(raw, dict):
        raw = {}
    return SuccessCriteria(
        max_primary_arm_mean_increase_hours=float(
            raw.get("max_primary_arm_mean_increase_hours", 999.0)
        ),
        max_cost_ratio_intervention_over_control=float(
            raw.get("max_cost_ratio_intervention_over_control", 1.25)
        ),
        min_availability_ratio_guardrail=float(raw.get("min_availability_ratio_guardrail", 0.85)),
    )


def _optional_path(value: Any) -> Path | None:
    if value is None:
        return None
    return resolve_project_path(str(value))


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload

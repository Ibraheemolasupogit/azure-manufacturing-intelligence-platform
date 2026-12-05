"""Configuration loading for fault scenario generation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path
from manufacturing_intelligence.data_generation.catalog import EntityCatalog, build_catalog
from manufacturing_intelligence.data_generation.fault_simulation.schemas import (
    SAFE_FAULT_GENERATION_MODES,
    TRAJECTORY_KEYS,
)

TRACKED_PORTFOLIO_DIRS = ("data/raw", "reports", "outputs")


@dataclass(frozen=True)
class SensorThresholds:
    baseline: float
    warning: float
    critical: float
    unit: str


@dataclass(frozen=True)
class FaultSimulationConfig:
    """Validated fault injection profile."""

    profile_version: str
    contract_version: str
    schema_version: str
    random_seed: int
    generation_timestamp: str
    start_date: date
    end_date: date
    timezone: str
    generation_mode: str
    overwrite_existing: bool
    config_source_path: Path
    days: int
    catalog: EntityCatalog
    readings_per_machine_day: int
    trajectory_weights: dict[str, float]
    vibration: SensorThresholds
    temperature: SensorThresholds
    intermittent_spike_probability: float
    gradual_failure_day_fraction_min: float
    gradual_failure_day_fraction_max: float
    assignment_strategy: str


def default_output_dir() -> Path:
    return resolve_project_path(".generated/fault/raw")


def load_fault_config(config_path: Path | None = None) -> FaultSimulationConfig:
    path = config_path or project_root() / "configs" / "synthetic_fault_local.yaml"
    if not path.is_file():
        raise ConfigurationError(f"Fault simulation config not found: {path}")
    with path.open("r", encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if not isinstance(payload, dict):
        raise ConfigurationError("Fault simulation config must contain a mapping.")

    fault = _section(payload, "fault_simulation")
    entities = _section(payload, "entities")
    volumes = _section(payload, "volumes")
    scenarios = _section(payload, "scenarios")
    thresholds = _section(payload, "thresholds")

    mode = _required_str(fault, "generation_mode")
    if mode not in SAFE_FAULT_GENERATION_MODES:
        raise ConfigurationError(f"Unsupported fault generation_mode: {mode}")

    start = _parse_date(_required_str(fault, "start_date"))
    end = _parse_date(_required_str(fault, "end_date"))
    if end < start:
        raise ConfigurationError("end_date must be on or after start_date")
    days = (end - start).days + 1

    regions = tuple(_required_str_list(entities, "regions"))
    customer_segments = tuple(_required_str_list(entities, "customer_segments"))
    catalog = build_catalog(
        plant_count=_required_positive_int(entities, "plants"),
        lines_per_plant=_required_positive_int(entities, "lines_per_plant"),
        machines_per_line=_required_positive_int(entities, "machines_per_line"),
        product_count=_required_positive_int(entities, "products"),
        material_count=_required_positive_int(entities, "materials"),
        warehouse_count=_required_positive_int(entities, "warehouses"),
        supplier_count=_required_positive_int(entities, "suppliers"),
        customer_segments=customer_segments,
        regions=regions,
    )

    weights_raw = scenarios.get("trajectory_weights")
    if not isinstance(weights_raw, dict):
        raise ConfigurationError("scenarios.trajectory_weights must be a mapping")
    trajectory_weights = _normalise_trajectory_weights(weights_raw)

    vibration = _parse_sensor_thresholds(thresholds, "vibration")
    temperature = _parse_sensor_thresholds(thresholds, "temperature")

    return FaultSimulationConfig(
        profile_version=_required_str(fault, "profile_version"),
        contract_version=_required_str(fault, "contract_version"),
        schema_version=_required_str(fault, "schema_version"),
        random_seed=_required_int(fault, "random_seed"),
        generation_timestamp=_required_str(fault, "generation_timestamp"),
        start_date=start,
        end_date=end,
        timezone=_required_str(fault, "timezone"),
        generation_mode=mode,
        overwrite_existing=bool(fault.get("overwrite_existing", False)),
        config_source_path=path,
        days=days,
        catalog=catalog,
        readings_per_machine_day=_required_positive_int(volumes, "readings_per_machine_day"),
        trajectory_weights=trajectory_weights,
        vibration=vibration,
        temperature=temperature,
        intermittent_spike_probability=_required_probability(
            scenarios, "intermittent_spike_probability"
        ),
        gradual_failure_day_fraction_min=_required_fraction(
            scenarios, "gradual_failure_day_fraction_min"
        ),
        gradual_failure_day_fraction_max=_required_fraction(
            scenarios, "gradual_failure_day_fraction_max"
        ),
        assignment_strategy=_assignment_strategy(scenarios),
    )


def _assignment_strategy(scenarios: dict[str, Any]) -> str:
    value = scenarios.get("assignment_strategy", "weighted_random")
    if value not in {"weighted_random", "round_robin"}:
        raise ConfigurationError("assignment_strategy must be weighted_random or round_robin")
    return str(value)


def assert_output_path_allowed(output_dir: Path) -> None:
    """Enforce CR-2: generated fault artefacts must not land in tracked portfolio paths."""
    root = project_root().resolve()
    resolved = output_dir.resolve()
    for relative in TRACKED_PORTFOLIO_DIRS:
        blocked = (root / relative).resolve()
        if resolved == blocked or blocked in resolved.parents:
            raise ConfigurationError(
                f"CR-2 violation: fault generation output must not write under {relative}"
            )
    rel = resolved.relative_to(root) if root in resolved.parents else None
    if rel is not None and rel.parts and rel.parts[0] == "data" and ".generated" not in rel.parts:
        raise ConfigurationError("Fault generation must write under .generated/, not tracked data/")


def _normalise_trajectory_weights(raw: dict[str, Any]) -> dict[str, float]:
    weights: dict[str, float] = {}
    for key in TRAJECTORY_KEYS:
        if key not in raw:
            raise ConfigurationError(f"Missing trajectory weight: {key}")
        value = raw[key]
        if not isinstance(value, (int, float)) or value < 0:
            raise ConfigurationError(f"Invalid trajectory weight for {key}")
        weights[key] = float(value)
    extra = set(raw) - set(TRAJECTORY_KEYS)
    if extra:
        raise ConfigurationError(f"Unknown trajectory weights: {sorted(extra)}")
    total = sum(weights.values())
    if total <= 0:
        raise ConfigurationError("trajectory_weights must sum to a positive value")
    return {key: value / total for key, value in weights.items()}


def _parse_sensor_thresholds(section: dict[str, Any], name: str) -> SensorThresholds:
    block = section.get(name)
    if not isinstance(block, dict):
        raise ConfigurationError(f"thresholds.{name} must be a mapping")
    baseline = float(block["baseline"])
    warning = float(block["warning"])
    critical = float(block["critical"])
    unit = str(block["unit"])
    if not baseline < warning < critical:
        raise ConfigurationError(f"thresholds.{name} must satisfy baseline < warning < critical")
    return SensorThresholds(baseline=baseline, warning=warning, critical=critical, unit=unit)


def _section(payload: dict[str, Any], key: str) -> dict[str, Any]:
    section = payload.get(key)
    if not isinstance(section, dict):
        raise ConfigurationError(f"Missing config section: {key}")
    return section


def _required_str(mapping: dict[str, Any], key: str) -> str:
    value = mapping.get(key)
    if not isinstance(value, str) or not value.strip():
        raise ConfigurationError(f"Missing or invalid string: {key}")
    return value


def _required_int(mapping: dict[str, Any], key: str) -> int:
    value = mapping.get(key)
    if not isinstance(value, int):
        raise ConfigurationError(f"Missing or invalid integer: {key}")
    return value


def _required_positive_int(mapping: dict[str, Any], key: str) -> int:
    value = _required_int(mapping, key)
    if value <= 0:
        raise ConfigurationError(f"{key} must be positive")
    return value


def _required_str_list(mapping: dict[str, Any], key: str) -> list[str]:
    value = mapping.get(key)
    if not isinstance(value, list) or not value:
        raise ConfigurationError(f"Missing list: {key}")
    if not all(isinstance(item, str) and item for item in value):
        raise ConfigurationError(f"Invalid list entries: {key}")
    return value


def _parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ConfigurationError(f"Invalid ISO date: {value}") from error


def _required_probability(mapping: dict[str, Any], key: str) -> float:
    value = mapping.get(key)
    if not isinstance(value, (int, float)) or not 0.0 <= float(value) <= 1.0:
        raise ConfigurationError(f"Invalid probability: {key}")
    return float(value)


def _required_fraction(mapping: dict[str, Any], key: str) -> float:
    value = mapping.get(key)
    if not isinstance(value, (int, float)) or not 0.0 < float(value) <= 1.0:
        raise ConfigurationError(f"Invalid fraction: {key}")
    return float(value)

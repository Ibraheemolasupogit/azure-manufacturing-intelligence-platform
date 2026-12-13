"""Configuration for industrial reliability analytical runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path


@dataclass(frozen=True)
class IndustrialReliabilityPaths:
    reliability_observations_path: Path
    failure_events_path: Path
    maintenance_events_path: Path
    fault_manifest_path: Path | None
    ground_truth_labels_path: Path | None
    output_directory: Path
    overwrite: bool


@dataclass(frozen=True)
class IndustrialReliabilityConfig:
    profile_version: str
    confidence_level: float
    rmst_horizon_hours: float | None
    survival_horizons_hours: tuple[float, ...]
    rul_landmark_hours: float
    rul_remaining_horizon_hours: float
    write_markdown_report: bool
    paths: IndustrialReliabilityPaths


def load_industrial_reliability_config(path: Path | None = None) -> IndustrialReliabilityConfig:
    config_path = path or (project_root() / "configs" / "industrial_reliability_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("industrial_reliability")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an industrial_reliability section")
    horizons = section.get("survival_horizons_hours") or []
    if not isinstance(horizons, list):
        raise ConfigurationError("survival_horizons_hours must be a list")
    return IndustrialReliabilityConfig(
        profile_version=str(section["profile_version"]),
        confidence_level=float(section.get("confidence_level", 0.95)),
        rmst_horizon_hours=_optional_float(section.get("rmst_horizon_hours")),
        survival_horizons_hours=tuple(float(item) for item in horizons),
        rul_landmark_hours=float(section.get("rul_landmark_hours", 1.0)),
        rul_remaining_horizon_hours=float(section.get("rul_remaining_horizon_hours", 24.0)),
        write_markdown_report=bool(section.get("write_markdown_report", True)),
        paths=IndustrialReliabilityPaths(
            reliability_observations_path=resolve_project_path(
                str(section["reliability_observations_path"])
            ),
            failure_events_path=resolve_project_path(str(section["failure_events_path"])),
            maintenance_events_path=resolve_project_path(str(section["maintenance_events_path"])),
            fault_manifest_path=_optional_path(section.get("fault_manifest_path")),
            ground_truth_labels_path=_optional_path(section.get("ground_truth_labels_path")),
            output_directory=resolve_project_path(str(section["output_directory"])),
            overwrite=bool(section.get("overwrite", False)),
        ),
    )


def _optional_path(value: Any) -> Path | None:
    if value is None:
        return None
    return resolve_project_path(str(value))


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload

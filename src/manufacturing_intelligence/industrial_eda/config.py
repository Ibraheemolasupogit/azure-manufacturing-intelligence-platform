"""Configuration for industrial EDA analytical runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path


@dataclass(frozen=True)
class IndustrialEdaPaths:
    production_events_path: Path
    quality_checks_path: Path
    fault_telemetry_path: Path | None
    fault_labels_path: Path | None
    manufacturing_kpi_directory: Path | None
    quality_analytics_directory: Path | None
    output_directory: Path
    overwrite: bool


@dataclass(frozen=True)
class IndustrialEdaConfig:
    profile_version: str
    random_seed: int
    paths: IndustrialEdaPaths
    confidence_level: float
    write_markdown_report: bool
    write_plots: bool


def load_industrial_eda_config(path: Path | None = None) -> IndustrialEdaConfig:
    config_path = path or (project_root() / "configs" / "industrial_eda_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("industrial_eda")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an industrial_eda section")
    return IndustrialEdaConfig(
        profile_version=str(section["profile_version"]),
        random_seed=int(section.get("random_seed", 0)),
        confidence_level=float(section.get("confidence_level", 0.95)),
        write_markdown_report=bool(section.get("write_markdown_report", True)),
        write_plots=bool(section.get("write_plots", True)),
        paths=IndustrialEdaPaths(
            production_events_path=resolve_project_path(str(section["production_events_path"])),
            quality_checks_path=resolve_project_path(str(section["quality_checks_path"])),
            fault_telemetry_path=_optional_path(section.get("fault_telemetry_path")),
            fault_labels_path=_optional_path(section.get("fault_labels_path")),
            manufacturing_kpi_directory=_optional_path(section.get("manufacturing_kpi_directory")),
            quality_analytics_directory=_optional_path(section.get("quality_analytics_directory")),
            output_directory=resolve_project_path(str(section["output_directory"])),
            overwrite=bool(section.get("overwrite", False)),
        ),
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

"""Configuration for manufacturing KPI runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path
from manufacturing_intelligence.manufacturing_kpi.synthetic_time_evidence import (
    ShiftTemplate,
    shift_templates_from_mapping,
)


@dataclass(frozen=True)
class ReportingWindow:
    window_id: str
    start_utc: str
    end_utc: str


@dataclass(frozen=True)
class ManufacturingKpiPaths:
    production_events_path: Path
    time_evidence_path: Path | None
    output_directory: Path
    overwrite: bool


@dataclass(frozen=True)
class ManufacturingKpiConfig:
    profile_version: str
    paths: ManufacturingKpiPaths
    reporting_windows: tuple[ReportingWindow, ...]
    generate_synthetic_time_evidence: bool
    include_portfolio_quantity_only_machines: bool
    shift_templates: dict[str, ShiftTemplate]
    default_shift: ShiftTemplate


def load_manufacturing_kpi_config(path: Path | None = None) -> ManufacturingKpiConfig:
    config_path = path or (project_root() / "configs" / "manufacturing_kpi_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("manufacturing_kpi")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain a manufacturing_kpi section")
    output_dir = resolve_project_path(str(section["output_directory"]))
    time_evidence = section.get("time_evidence_path")
    templates_section = section.get("shift_templates", {})
    default_section = section.get(
        "default_shift",
        {"shift_duration_hours": 8.0, "planned_exclusion_minutes": 30.0},
    )
    windows_raw = section.get("reporting_windows", [])
    if not windows_raw:
        raise ConfigurationError("manufacturing_kpi.reporting_windows must not be empty")
    windows = tuple(
        ReportingWindow(
            window_id=str(item["window_id"]),
            start_utc=str(item["start_utc"]),
            end_utc=str(item["end_utc"]),
        )
        for item in windows_raw
    )
    return ManufacturingKpiConfig(
        profile_version=str(section["profile_version"]),
        paths=ManufacturingKpiPaths(
            production_events_path=resolve_project_path(str(section["production_events_path"])),
            time_evidence_path=(
                resolve_project_path(str(time_evidence)) if time_evidence else None
            ),
            output_directory=output_dir,
            overwrite=bool(section.get("overwrite", False)),
        ),
        reporting_windows=windows,
        generate_synthetic_time_evidence=bool(
            section.get("generate_synthetic_time_evidence", False)
        ),
        include_portfolio_quantity_only_machines=bool(
            section.get("include_portfolio_quantity_only_machines", True)
        ),
        shift_templates=shift_templates_from_mapping(templates_section),
        default_shift=ShiftTemplate(
            shift_duration_hours=float(default_section["shift_duration_hours"]),
            planned_exclusion_minutes=float(default_section["planned_exclusion_minutes"]),
        ),
    )


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    payload = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload

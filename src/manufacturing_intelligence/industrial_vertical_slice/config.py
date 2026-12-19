"""Configuration loader for industrial vertical slice runs."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError


@dataclass(frozen=True)
class UpstreamPaths:
    anomaly_output_directory: Path
    manufacturing_kpi_output_directory: Path
    failure_risk_output_directory: Path
    telemetry_path: Path
    fault_manifest_path: Path


@dataclass(frozen=True)
class ReportingWindow:
    window_id: str
    start_utc: str
    end_utc: str


@dataclass(frozen=True)
class VerticalSliceConfig:
    profile_version: str
    output_directory: Path
    overwrite: bool
    upstream: UpstreamPaths
    prediction_horizon_hours: float
    write_markdown_report: bool
    reporting_window: ReportingWindow
    prefer_kpi_coverage_for_anchor: bool


def _require_mapping(section: Any, key: str) -> dict[str, Any]:
    if not isinstance(section, dict):
        raise ConfigurationError(f"Config root must be a mapping; missing '{key}' section")
    value = section.get(key)
    if not isinstance(value, dict):
        raise ConfigurationError(f"Missing or invalid '{key}' mapping")
    return value


def load_vertical_slice_config(config_path: Path | None) -> VerticalSliceConfig:
    path = config_path or Path("configs/industrial_vertical_slice_ci.yaml")
    if not path.is_file():
        raise ConfigurationError(f"Config not found: {path}")
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    section = _require_mapping(raw, "industrial_vertical_slice")
    upstream_section = _require_mapping(section, "upstream")
    paths_section = _require_mapping(upstream_section, "paths")

    def _path(key: str) -> Path:
        value = paths_section.get(key)
        if not value:
            raise ConfigurationError(f"upstream.paths.{key} is required")
        return Path(str(value))

    window_section = section.get("reporting_window") or {
        "window_id": "2026-01-portfolio-shift-1",
        "start_utc": "2026-01-01T00:00:00Z",
        "end_utc": "2026-02-01T00:00:00Z",
    }
    anchor_section = (
        _require_mapping(section, "anchor_selection") if "anchor_selection" in section else {}
    )

    return VerticalSliceConfig(
        profile_version=str(section.get("profile_version", "")),
        output_directory=Path(
            str(section.get("output_directory", ".generated/ci/industrial_vertical_slice"))
        ),
        overwrite=bool(section.get("overwrite", False)),
        upstream=UpstreamPaths(
            anomaly_output_directory=_path("anomaly_output_directory"),
            manufacturing_kpi_output_directory=_path("manufacturing_kpi_output_directory"),
            failure_risk_output_directory=_path("failure_risk_output_directory"),
            telemetry_path=_path("telemetry_path"),
            fault_manifest_path=_path("fault_manifest_path"),
        ),
        prediction_horizon_hours=float(section.get("prediction_horizon_hours", 24.0)),
        write_markdown_report=bool(section.get("write_markdown_report", True)),
        reporting_window=ReportingWindow(
            window_id=str(window_section["window_id"]),
            start_utc=str(window_section["start_utc"]),
            end_utc=str(window_section["end_utc"]),
        ),
        prefer_kpi_coverage_for_anchor=bool(anchor_section.get("prefer_kpi_coverage", False)),
    )

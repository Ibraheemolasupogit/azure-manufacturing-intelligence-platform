"""Configuration for M06 streaming simulator and medallion pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError
from manufacturing_intelligence.common.paths import project_root, resolve_project_path


@dataclass(frozen=True)
class SourceLimits:
    max_telemetry_rows: int | None
    max_production_rows: int | None
    max_quality_rows: int | None


@dataclass(frozen=True)
class SourcePaths:
    telemetry_jsonl: Path | None
    production_jsonl: Path | None
    quality_csv: Path | None
    limits: SourceLimits


@dataclass(frozen=True)
class SimulatorSettings:
    replay_seed: int
    micro_batch_size: int
    replay_rate_events_per_second: float
    duplicate_delivery_fraction: float
    out_of_order_fraction: float
    late_arrival_fraction: float
    late_arrival_offset_seconds: int
    invalid_event_fraction: float
    conflicting_payload_fraction: float
    interrupt_after_batches: int | None


@dataclass(frozen=True)
class SilverSettings:
    late_arrival_policy: str
    max_lateness_seconds: int


@dataclass(frozen=True)
class StreamingPaths:
    output_directory: Path
    overwrite: bool


@dataclass(frozen=True)
class IndustrialStreamingConfig:
    profile_version: str
    random_seed: int
    paths: StreamingPaths
    sources: SourcePaths
    simulator: SimulatorSettings
    silver: SilverSettings


def load_industrial_streaming_config(path: Path | None = None) -> IndustrialStreamingConfig:
    config_path = path or (project_root() / "configs" / "industrial_streaming_ci.yaml")
    payload = _read_yaml(config_path)
    section = payload.get("industrial_streaming")
    if not isinstance(section, dict):
        raise ConfigurationError("Config must contain an industrial_streaming section")
    sources_section = section.get("sources", {})
    limits_section = sources_section.get("limits", {})
    simulator_section = section.get("simulator", {})
    silver_section = section.get("silver", {})
    output_dir = resolve_project_path(str(section["output_directory"]))
    sources = SourcePaths(
        telemetry_jsonl=_optional_path(sources_section.get("telemetry_jsonl")),
        production_jsonl=_optional_path(sources_section.get("production_jsonl")),
        quality_csv=_optional_path(sources_section.get("quality_csv")),
        limits=SourceLimits(
            max_telemetry_rows=_optional_int(limits_section.get("max_telemetry_rows")),
            max_production_rows=_optional_int(limits_section.get("max_production_rows")),
            max_quality_rows=_optional_int(limits_section.get("max_quality_rows")),
        ),
    )
    simulator = SimulatorSettings(
        replay_seed=int(simulator_section.get("replay_seed", section.get("random_seed", 42))),
        micro_batch_size=int(simulator_section.get("micro_batch_size", 8)),
        replay_rate_events_per_second=float(
            simulator_section.get("replay_rate_events_per_second", 0)
        ),
        duplicate_delivery_fraction=float(
            simulator_section.get("duplicate_delivery_fraction", 0.0)
        ),
        out_of_order_fraction=float(simulator_section.get("out_of_order_fraction", 0.0)),
        late_arrival_fraction=float(simulator_section.get("late_arrival_fraction", 0.0)),
        late_arrival_offset_seconds=int(simulator_section.get("late_arrival_offset_seconds", 300)),
        invalid_event_fraction=float(simulator_section.get("invalid_event_fraction", 0.0)),
        conflicting_payload_fraction=float(
            simulator_section.get("conflicting_payload_fraction", 0.0)
        ),
        interrupt_after_batches=_optional_int(simulator_section.get("interrupt_after_batches")),
    )
    silver = SilverSettings(
        late_arrival_policy=str(silver_section.get("late_arrival_policy", "quarantine")),
        max_lateness_seconds=int(silver_section.get("max_lateness_seconds", 3600)),
    )
    return IndustrialStreamingConfig(
        profile_version=str(section.get("profile_version", "unknown")),
        random_seed=int(section.get("random_seed", simulator.replay_seed)),
        paths=StreamingPaths(output_directory=output_dir, overwrite=bool(section.get("overwrite"))),
        sources=sources,
        simulator=simulator,
        silver=silver,
    )


def _optional_path(value: Any) -> Path | None:
    if value is None:
        return None
    return resolve_project_path(str(value))


def _optional_int(value: Any) -> int | None:
    if value is None:
        return None
    return int(value)


def _read_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigurationError(f"Config file not found: {path}")
    with path.open(encoding="utf-8") as handle:
        payload = yaml.safe_load(handle) or {}
    if not isinstance(payload, dict):
        raise ConfigurationError(f"Config root must be a mapping: {path}")
    return payload

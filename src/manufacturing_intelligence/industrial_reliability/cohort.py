"""Reliability episode cohort construction and validation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_reliability.time_utils import hours_between


@dataclass(frozen=True)
class ReliabilityEpisode:
    episode_id: str
    machine_id: str
    observation_start: str
    observation_end: str
    prediction_time: str
    calendar_duration_hours: float
    operational_exposure_hours: float
    event_observed: bool
    right_censored: bool
    censoring_reason: str
    event_time: str | None
    failure_id: str | None
    failure_mode: str | None
    maintenance_count: int
    maintenance_intervention: bool
    scenario_provenance: str


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"Missing JSONL dataset: {path}")
    rows: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DataContractError(f"Invalid JSONL {path} line {line_number}: {exc}") from exc
        if isinstance(payload, dict):
            rows.append(payload)
    return rows


def build_reliability_cohort(
    *,
    reliability_path: Path,
    failure_events_path: Path,
    maintenance_events_path: Path,
    fault_manifest_path: Path | None,
) -> tuple[list[ReliabilityEpisode], dict[str, Any]]:
    reliability_rows = load_jsonl(reliability_path)
    failures = {row["machine_id"]: row for row in load_jsonl(failure_events_path)}
    maintenance_rows = load_jsonl(maintenance_events_path)
    failures_by_id = {row["failure_id"]: row for row in failures.values() if row.get("failure_id")}
    maintenance_by_machine: dict[str, int] = {}
    preventive_by_machine: dict[str, int] = {}
    for row in maintenance_rows:
        machine_id = str(row["machine_id"])
        maintenance_by_machine[machine_id] = maintenance_by_machine.get(machine_id, 0) + 1
        if str(row.get("event_type", "")).lower() == "preventive":
            preventive_by_machine[machine_id] = preventive_by_machine.get(machine_id, 0) + 1

    provenance: dict[str, Any] = {
        "reliability_observations": _file_provenance(reliability_path),
        "failure_events": _file_provenance(failure_events_path),
        "maintenance_events": _file_provenance(maintenance_events_path),
    }
    if fault_manifest_path and fault_manifest_path.is_file():
        provenance["fault_manifest"] = _file_provenance(fault_manifest_path)

    episodes: list[ReliabilityEpisode] = []
    seen_machines: set[str] = set()
    for row in reliability_rows:
        machine_id = str(row["machine_id"])
        if machine_id in seen_machines:
            raise DataContractError(f"Duplicate reliability episode for asset: {machine_id}")
        seen_machines.add(machine_id)
        failed = bool(row["failed_during_window"])
        censored = bool(row["right_censored"])
        if failed == censored:
            raise DataContractError(
                f"Episode {row.get('observation_id')} must be failure XOR censoring"
            )
        observation_start = str(row["observation_start"])
        observation_end = str(row["observation_end"])
        calendar_window = hours_between(observation_start, observation_end)
        if calendar_window <= 0:
            raise DataContractError(f"Non-positive calendar window for {machine_id}")
        exposure = float(row["operational_exposure_hours"])
        if exposure < 0:
            raise DataContractError(f"Negative exposure for {machine_id}")
        event_time = str(row.get("event_time") or "") or None
        if failed:
            if not event_time:
                raise DataContractError(f"Failed episode missing event_time: {machine_id}")
            event_hours = hours_between(observation_start, event_time)
            if event_hours <= 0:
                raise DataContractError(f"Non-positive failure time for {machine_id}")
            if event_hours > calendar_window + 1e-6:
                raise DataContractError(f"Failure after observation window for {machine_id}")
            duration = event_hours
            censoring_reason = "failure_observed"
        else:
            duration = calendar_window
            censoring_reason = "administrative_window_end"
            if event_time:
                raise DataContractError(f"Censored episode must not carry event_time: {machine_id}")
        failure_id = str(row.get("failure_id") or "") or None
        failure_mode = None
        if failure_id and failure_id in failures_by_id:
            failure_mode = str(failures_by_id[failure_id].get("failure_mode") or "") or None
        maint_count = int(row.get("maintenance_count", maintenance_by_machine.get(machine_id, 0)))
        episodes.append(
            ReliabilityEpisode(
                episode_id=str(row["observation_id"]),
                machine_id=machine_id,
                observation_start=observation_start,
                observation_end=observation_end,
                prediction_time=str(row["prediction_time"]),
                calendar_duration_hours=float(duration),
                operational_exposure_hours=exposure,
                event_observed=failed,
                right_censored=censored,
                censoring_reason=censoring_reason,
                event_time=event_time,
                failure_id=failure_id,
                failure_mode=failure_mode,
                maintenance_count=maint_count,
                maintenance_intervention=preventive_by_machine.get(machine_id, 0) > 0,
                scenario_provenance="synthetic_fault_simulation",
            )
        )
    summary = {
        "episode_count": len(episodes),
        "failure_count": sum(1 for item in episodes if item.event_observed),
        "censored_count": sum(1 for item in episodes if item.right_censored),
        "independent_asset_count": len(seen_machines),
        "statistical_unit": "machine_id",
        "calendar_time_unit": "hours",
        "exposure_unit": "operational_hours",
        "maintenance_reset_assumption": (
            "Preventive maintenance is not treated as a failure event; "
            "episodes remain one row per machine per simulation window."
        ),
        "provenance": provenance,
    }
    return episodes, summary


def _file_provenance(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "sha256": sha256_file(path),
        "bytes": path.stat().st_size,
    }

"""Production time-evidence contract loading and runtime derivation."""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC
from pathlib import Path
from typing import Any

from manufacturing_intelligence.manufacturing_kpi.time_windows import (
    clip_half_open,
    interval_seconds,
    merge_half_open_intervals,
    merged_duration_seconds,
    parse_utc_timestamp,
)


@dataclass(frozen=True)
class DowntimeInterval:
    start_utc: str
    end_utc: str

    def as_datetimes(self) -> tuple[Any, Any]:
        return parse_utc_timestamp(self.start_utc), parse_utc_timestamp(self.end_utc)


@dataclass(frozen=True)
class ProductionTimeEvidence:
    interval_id: str
    plant_id: str
    production_line_id: str
    machine_id: str
    reporting_window_id: str
    planned_start_utc: str
    planned_end_utc: str
    planned_exclusion_seconds: float
    ideal_cycle_time_seconds: float
    ideal_cycle_time_provenance: str
    downtime_intervals: tuple[DowntimeInterval, ...]
    linked_event_ids: tuple[str, ...]
    evidence_class: str
    assumptions: str

    @classmethod
    def from_mapping(cls, record: Mapping[str, Any]) -> ProductionTimeEvidence:
        downtime_raw = record.get("downtime_intervals", [])
        downtime = tuple(
            DowntimeInterval(start_utc=str(item["start_utc"]), end_utc=str(item["end_utc"]))
            for item in downtime_raw
        )
        linked = record.get("linked_event_ids", [])
        return cls(
            interval_id=str(record["interval_id"]),
            plant_id=str(record["plant_id"]),
            production_line_id=str(record["production_line_id"]),
            machine_id=str(record["machine_id"]),
            reporting_window_id=str(record["reporting_window_id"]),
            planned_start_utc=str(record["planned_start_utc"]),
            planned_end_utc=str(record["planned_end_utc"]),
            planned_exclusion_seconds=float(record["planned_exclusion_seconds"]),
            ideal_cycle_time_seconds=float(record["ideal_cycle_time_seconds"]),
            ideal_cycle_time_provenance=str(record["ideal_cycle_time_provenance"]),
            downtime_intervals=downtime,
            linked_event_ids=tuple(str(item) for item in linked),
            evidence_class=str(record["evidence_class"]),
            assumptions=str(record.get("assumptions", "")),
        )


@dataclass(frozen=True)
class RuntimeDerivation:
    planned_production_seconds: float
    downtime_seconds: float
    run_time_seconds: float
    merged_downtime_intervals: tuple[tuple[str, str], ...]
    reason_codes: tuple[str, ...]


def derive_runtime(evidence: ProductionTimeEvidence) -> RuntimeDerivation:
    planned_start = parse_utc_timestamp(evidence.planned_start_utc)
    planned_end = parse_utc_timestamp(evidence.planned_end_utc)
    gross_seconds = interval_seconds(planned_start, planned_end)
    planned_production_seconds = gross_seconds - evidence.planned_exclusion_seconds
    clipped: list[tuple[Any, Any]] = []
    for downtime in evidence.downtime_intervals:
        start, end = downtime.as_datetimes()
        clipped_interval = clip_half_open(start, end, planned_start, planned_end)
        if clipped_interval is not None:
            clipped.append(clipped_interval)
    merged = merge_half_open_intervals(clipped)
    downtime_seconds = merged_duration_seconds(merged)
    run_time_seconds = planned_production_seconds - downtime_seconds
    reason_codes: tuple[str, ...] = ()
    merged_serialised = tuple(
        (
            start.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        )
        for start, end in merged
    )
    return RuntimeDerivation(
        planned_production_seconds=planned_production_seconds,
        downtime_seconds=downtime_seconds,
        run_time_seconds=run_time_seconds,
        merged_downtime_intervals=merged_serialised,
        reason_codes=reason_codes,
    )


def load_time_evidence(path: Path) -> list[ProductionTimeEvidence]:
    records: list[ProductionTimeEvidence] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        records.append(ProductionTimeEvidence.from_mapping(json.loads(line)))
    return records


def serialise_time_evidence(records: list[ProductionTimeEvidence]) -> str:
    lines: list[str] = []
    for record in records:
        payload = {
            "interval_id": record.interval_id,
            "plant_id": record.plant_id,
            "production_line_id": record.production_line_id,
            "machine_id": record.machine_id,
            "reporting_window_id": record.reporting_window_id,
            "planned_start_utc": record.planned_start_utc,
            "planned_end_utc": record.planned_end_utc,
            "planned_exclusion_seconds": record.planned_exclusion_seconds,
            "ideal_cycle_time_seconds": record.ideal_cycle_time_seconds,
            "ideal_cycle_time_provenance": record.ideal_cycle_time_provenance,
            "downtime_intervals": [
                {"start_utc": item.start_utc, "end_utc": item.end_utc}
                for item in record.downtime_intervals
            ],
            "linked_event_ids": list(record.linked_event_ids),
            "evidence_class": record.evidence_class,
            "assumptions": record.assumptions,
        }
        lines.append(json.dumps(payload, sort_keys=True))
    return "\n".join(lines) + ("\n" if lines else "")

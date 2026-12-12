"""Deterministic synthetic production time evidence (CR-2 supplemental, .generated only)."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, timedelta
from typing import Any

from manufacturing_intelligence.manufacturing_kpi.io import GovernedProductionRecord
from manufacturing_intelligence.manufacturing_kpi.time_evidence import (
    DowntimeInterval,
    ProductionTimeEvidence,
)
from manufacturing_intelligence.manufacturing_kpi.time_windows import parse_utc_timestamp


@dataclass(frozen=True)
class ShiftTemplate:
    shift_duration_hours: float
    planned_exclusion_minutes: float


def _interval_id(machine_id: str, order_id: str, window_id: str) -> str:
    digest = hashlib.sha256(f"{machine_id}|{order_id}|{window_id}".encode()).hexdigest()
    return f"PTI-{digest[:16]}"


def build_synthetic_time_evidence(
    events: list[GovernedProductionRecord],
    *,
    reporting_window_id: str,
    window_start_utc: str,
    window_end_utc: str,
    shift_templates: dict[str, ShiftTemplate],
    default_shift: ShiftTemplate,
) -> list[ProductionTimeEvidence]:
    window_start = parse_utc_timestamp(window_start_utc)
    window_end = parse_utc_timestamp(window_end_utc)
    grouped: dict[tuple[str, str, str, str], list[GovernedProductionRecord]] = {}
    for record in events:
        event = record.event
        key = (
            event.plant_id,
            event.production_line_id,
            event.machine_id,
            event.production_order_id,
        )
        grouped.setdefault(key, []).append(record)

    evidence_rows: list[ProductionTimeEvidence] = []
    for (plant_id, line_id, machine_id, order_id), group in sorted(grouped.items()):
        group.sort(key=lambda item: item.sort_key)
        shift_id = group[0].event.shift_id
        template = shift_templates.get(shift_id, default_shift)
        anchor = parse_utc_timestamp(group[0].event.event_timestamp)
        if anchor < window_start:
            anchor = window_start
        planned_end = anchor + timedelta(hours=template.shift_duration_hours)
        if planned_end > window_end:
            planned_end = window_end
        if planned_end <= anchor:
            continue
        exclusion_seconds = template.planned_exclusion_minutes * 60.0
        ideal_cycles = [item.event.target_cycle_time_seconds for item in group]
        ideal_cycle = float(min(ideal_cycles))
        downtime_minutes = max(item.event.downtime_duration_minutes for item in group)
        downtime_seconds = float(downtime_minutes * 60)
        downtime_end = min(anchor + timedelta(seconds=downtime_seconds), planned_end)
        downtime_intervals: tuple[DowntimeInterval, ...] = ()
        if downtime_seconds > 0 and downtime_end > anchor:
            downtime_intervals = (
                DowntimeInterval(
                    start_utc=anchor.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    end_utc=downtime_end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                ),
            )
        linked_ids = tuple(item.event.event_id for item in group)
        evidence_rows.append(
            ProductionTimeEvidence(
                interval_id=_interval_id(machine_id, order_id, reporting_window_id),
                plant_id=plant_id,
                production_line_id=line_id,
                machine_id=machine_id,
                reporting_window_id=reporting_window_id,
                planned_start_utc=anchor.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                planned_end_utc=planned_end.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                planned_exclusion_seconds=exclusion_seconds,
                ideal_cycle_time_seconds=ideal_cycle,
                ideal_cycle_time_provenance="target_cycle_time_from_events",
                downtime_intervals=downtime_intervals,
                linked_event_ids=linked_ids,
                evidence_class="synthetic_assumed",
                assumptions=(
                    "Shift duration and exclusions from KPI profile templates; "
                    "downtime block anchored at earliest linked event timestamp."
                ),
            )
        )
    return evidence_rows


def shift_templates_from_mapping(payload: dict[str, Any]) -> dict[str, ShiftTemplate]:
    templates: dict[str, ShiftTemplate] = {}
    for shift_id, item in payload.items():
        templates[shift_id] = ShiftTemplate(
            shift_duration_hours=float(item["shift_duration_hours"]),
            planned_exclusion_minutes=float(item["planned_exclusion_minutes"]),
        )
    return templates

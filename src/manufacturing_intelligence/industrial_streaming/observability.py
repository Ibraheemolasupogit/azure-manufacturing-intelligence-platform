"""Cross-layer event accounting and processing observability."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_streaming.silver import SilverState


@dataclass(frozen=True)
class LayerCounts:
    received: int
    accepted: int
    quarantined: int
    duplicate_deliveries: int
    conflicting_event_ids: int
    late_events: int
    out_of_order_events: int


def build_observability_report(
    *,
    events_planned: int,
    bronze_appended: int,
    silver_state: SilverState,
    silver_accepted: int,
    silver_quarantined: int,
    gold_telemetry_rows: int,
    gold_accepted_events: int,
    processing_started_perf: float,
    processing_finished_perf: float,
    replay_outcome: str,
    delivery_guarantee: str,
    terminal_dispositions: dict[str, Any] | None = None,
    canonical_gold_checksum: str | None = None,
) -> dict[str, Any]:
    elapsed_ms = int((processing_finished_perf - processing_started_perf) * 1000)
    throughput = (bronze_appended / elapsed_ms * 1000) if elapsed_ms > 0 else float(bronze_appended)
    bronze_layer = LayerCounts(
        received=bronze_appended,
        accepted=bronze_appended,
        quarantined=0,
        duplicate_deliveries=silver_state.duplicate_deliveries,
        conflicting_event_ids=silver_state.conflicting_event_ids,
        late_events=silver_state.late_events,
        out_of_order_events=silver_state.out_of_order_events,
    )
    silver_layer = LayerCounts(
        received=bronze_appended,
        accepted=silver_accepted,
        quarantined=silver_quarantined,
        duplicate_deliveries=silver_state.duplicate_deliveries,
        conflicting_event_ids=silver_state.conflicting_event_ids,
        late_events=silver_state.late_events,
        out_of_order_events=silver_state.out_of_order_events,
    )
    gold_layer = LayerCounts(
        received=silver_accepted,
        accepted=gold_accepted_events,
        quarantined=0,
        duplicate_deliveries=0,
        conflicting_event_ids=0,
        late_events=0,
        out_of_order_events=0,
    )
    reconciliation = _reconcile(events_planned, bronze_layer, silver_layer, gold_layer)
    return {
        "observability_schema_version": "1.0.0",
        "measured_processing_elapsed_ms": elapsed_ms,
        "measured_throughput_events_per_second": throughput,
        "simulated_timing_note": (
            "Simulator event timestamps are synthetic; "
            "measured_* fields are wall-clock performance."
        ),
        "replay_outcome": replay_outcome,
        "delivery_guarantee": delivery_guarantee,
        "layers": {
            "bronze": bronze_layer.__dict__,
            "silver": silver_layer.__dict__,
            "gold": gold_layer.__dict__,
        },
        "gold_telemetry_rows": gold_telemetry_rows,
        "event_reconciliation": reconciliation,
        "terminal_dispositions": terminal_dispositions or {},
        "canonical_gold_checksum": canonical_gold_checksum,
    }


def write_observability_report(output_directory: Path, report: dict[str, Any]) -> Path:
    path = output_directory / "observability" / "streaming_observability.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    return path


def processing_timer() -> float:
    return time.perf_counter()


def _reconcile(
    events_planned: int,
    bronze: LayerCounts,
    silver: LayerCounts,
    gold: LayerCounts,
) -> dict[str, Any]:
    silver_accounted = silver.accepted + silver.quarantined + silver.duplicate_deliveries
    ok = silver_accounted == bronze.received
    return {
        "events_planned": events_planned,
        "bronze_received": bronze.received,
        "silver_accounted": silver_accounted,
        "silver_accepted_plus_quarantine_balanced": ok,
        "gold_curated_events": gold.accepted,
        "duplicate_deliveries_excluded_from_silver_accepted": True,
    }

"""Governed source materialisation for deterministic streaming replay."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.industrial_streaming.config import SourcePaths
from manufacturing_intelligence.industrial_streaming.contract import (
    StreamingEventType,
    build_envelope,
)

JsonRecord = dict[str, Any]


@dataclass(frozen=True)
class GovernedSourceEvent:
    envelope: Any  # StreamingEventEnvelope — avoid circular import in typing
    source_dataset: str
    source_record_key: str


def load_governed_events(
    paths: SourcePaths,
    *,
    replay_seed: int,
) -> list[GovernedSourceEvent]:
    events: list[GovernedSourceEvent] = []
    correlation_root = f"replay-{replay_seed}"
    if paths.telemetry_jsonl and paths.telemetry_jsonl.is_file():
        events.extend(
            _telemetry_events(
                paths.telemetry_jsonl,
                limits=paths.limits.max_telemetry_rows,
                correlation_root=correlation_root,
            )
        )
    if paths.production_jsonl and paths.production_jsonl.is_file():
        events.extend(
            _production_events(
                paths.production_jsonl,
                limits=paths.limits.max_production_rows,
                correlation_root=correlation_root,
            )
        )
    if paths.quality_csv and paths.quality_csv.is_file():
        events.extend(
            _quality_events(
                paths.quality_csv,
                limits=paths.limits.max_quality_rows,
                correlation_root=correlation_root,
            )
        )
    events.sort(key=lambda item: (item.envelope.event_timestamp, item.envelope.event_id))
    return events


def _read_jsonl(path: Path, limit: int | None) -> list[JsonRecord]:
    records: list[JsonRecord] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
            if limit is not None and len(records) >= limit:
                break
    return records


def _telemetry_events(
    path: Path,
    *,
    limits: int | None,
    correlation_root: str,
) -> list[GovernedSourceEvent]:
    out: list[GovernedSourceEvent] = []
    for index, record in enumerate(_read_jsonl(path, limits)):
        event_id = f"EVT-TEL-{record['sensor_event_id']}"
        payload = dict(record)
        lineage_id = f"{path.name}:{record['sensor_event_id']}"
        envelope = build_envelope(
            event_id=event_id,
            event_type=StreamingEventType.EQUIPMENT_TELEMETRY.value,
            event_timestamp=str(record["timestamp"]),
            ingestion_timestamp=str(record["timestamp"]),
            source_id="governed_telemetry_batch",
            asset_id=str(record["machine_id"]),
            sequence_number=index + 1,
            correlation_id=f"{correlation_root}:telemetry",
            lineage_id=lineage_id,
            payload=payload,
        )
        out.append(
            GovernedSourceEvent(
                envelope=envelope,
                source_dataset="instrumented_equipment_health",
                source_record_key=str(record["sensor_event_id"]),
            )
        )
    return out


def _production_events(
    path: Path,
    *,
    limits: int | None,
    correlation_root: str,
) -> list[GovernedSourceEvent]:
    out: list[GovernedSourceEvent] = []
    for index, record in enumerate(_read_jsonl(path, limits)):
        event_id = f"EVT-PROD-{record['event_id']}"
        payload = dict(record)
        lineage_id = f"{path.name}:{record['event_id']}"
        envelope = build_envelope(
            event_id=event_id,
            event_type=StreamingEventType.PRODUCTION_EVENT.value,
            event_timestamp=str(record["event_timestamp"]),
            ingestion_timestamp=str(record["event_timestamp"]),
            source_id="governed_production_batch",
            asset_id=str(record["machine_id"]),
            sequence_number=index + 1,
            correlation_id=f"{correlation_root}:production",
            lineage_id=lineage_id,
            payload=payload,
        )
        out.append(
            GovernedSourceEvent(
                envelope=envelope,
                source_dataset="production_events",
                source_record_key=str(record["event_id"]),
            )
        )
    return out


def _quality_events(
    path: Path,
    *,
    limits: int | None,
    correlation_root: str,
) -> list[GovernedSourceEvent]:
    out: list[GovernedSourceEvent] = []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        for index, record in enumerate(reader):
            if limits is not None and index >= limits:
                break
            inspection_id = record["inspection_id"]
            event_id = f"EVT-QC-{inspection_id}"
            payload = dict(record)
            lineage_id = f"{path.name}:{inspection_id}"
            envelope = build_envelope(
                event_id=event_id,
                event_type=StreamingEventType.QUALITY_OBSERVATION.value,
                event_timestamp=str(record["inspection_timestamp"]),
                ingestion_timestamp=str(record["inspection_timestamp"]),
                source_id="governed_quality_batch",
                asset_id=str(record["machine_id"]),
                sequence_number=index + 1,
                correlation_id=f"{correlation_root}:quality",
                lineage_id=lineage_id,
                payload=payload,
            )
            out.append(
                GovernedSourceEvent(
                    envelope=envelope,
                    source_dataset="quality_checks",
                    source_record_key=inspection_id,
                )
            )
    return out

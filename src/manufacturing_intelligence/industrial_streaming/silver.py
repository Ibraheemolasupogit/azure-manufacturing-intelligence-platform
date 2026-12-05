"""Governed silver processing: validation, deduplication, and quarantine."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.domain.entities import (
    ProductionEvent,
    QualityObservation,
    TelemetryReading,
)
from manufacturing_intelligence.industrial_streaming.config import SilverSettings
from manufacturing_intelligence.industrial_streaming.contract import (
    EventContractError,
    StreamingEventEnvelope,
    StreamingEventType,
    validate_envelope,
)

QUARANTINE_SCHEMA_VERSION = "1.0.0"


@dataclass
class SilverState:
    accepted_checksum_by_event_id: dict[str, str] = field(default_factory=dict)
    accepted_arrival_sequences: list[int] = field(default_factory=list)
    duplicate_deliveries: int = 0
    conflicting_event_ids: int = 0
    quarantined_events: int = 0
    late_events: int = 0
    out_of_order_events: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "accepted_checksum_by_event_id": dict(self.accepted_checksum_by_event_id),
            "accepted_arrival_sequences": list(self.accepted_arrival_sequences),
            "duplicate_deliveries": self.duplicate_deliveries,
            "conflicting_event_ids": self.conflicting_event_ids,
            "quarantined_events": self.quarantined_events,
            "late_events": self.late_events,
            "out_of_order_events": self.out_of_order_events,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> SilverState:
        return cls(
            accepted_checksum_by_event_id=dict(payload.get("accepted_checksum_by_event_id", {})),
            accepted_arrival_sequences=list(payload.get("accepted_arrival_sequences", [])),
            duplicate_deliveries=int(payload.get("duplicate_deliveries", 0)),
            conflicting_event_ids=int(payload.get("conflicting_event_ids", 0)),
            quarantined_events=int(payload.get("quarantined_events", 0)),
            late_events=int(payload.get("late_events", 0)),
            out_of_order_events=int(payload.get("out_of_order_events", 0)),
        )


@dataclass(frozen=True)
class SilverProcessResult:
    accepted_records: list[dict[str, Any]]
    quarantine_records: list[dict[str, Any]]
    state: SilverState


def process_bronze_records(
    bronze_records: list[dict[str, Any]],
    settings: SilverSettings,
    state: SilverState | None = None,
) -> SilverProcessResult:
    active = state or SilverState()
    quarantined: list[dict[str, Any]] = []
    pending: list[tuple[dict[str, Any], StreamingEventEnvelope, dict[str, bool]]] = []
    for bronze in bronze_records:
        flags = bronze.get("delivery_flags", {})
        try:
            envelope = StreamingEventEnvelope.from_dict(bronze["envelope"])
        except EventContractError:
            active.quarantined_events += 1
            quarantined.append(
                _quarantine_record(
                    bronze,
                    reason_codes=["CONTRACT_INVALID"],
                    issues=["envelope failed contract parse"],
                )
            )
            continue
        pending.append((bronze, envelope, flags))
    pending.sort(
        key=lambda item: (
            item[1].event_timestamp,
            int(item[0].get("bronze_arrival_sequence", 0)),
        )
    )
    accepted: list[dict[str, Any]] = []
    last_event_time: str | None = None
    for bronze, envelope, flags in pending:
        arrival_sequence = int(bronze["bronze_arrival_sequence"])
        if flags.get("out_of_order"):
            active.out_of_order_events += 1
        if last_event_time and envelope.event_timestamp < last_event_time:
            active.out_of_order_events += 1
        last_event_time = envelope.event_timestamp
        contract_issues = validate_envelope(envelope)
        domain_issues = _domain_issues(envelope)
        lateness_seconds = _event_lateness_seconds(envelope)
        if lateness_seconds > settings.max_lateness_seconds:
            active.late_events += 1
            if settings.late_arrival_policy == "quarantine":
                quarantined.append(
                    _quarantine_record(
                        bronze,
                        reason_codes=["LATE_ARRIVAL"],
                        issues=[f"lateness_seconds={lateness_seconds}"],
                    )
                )
                active.quarantined_events += 1
                continue
        if contract_issues:
            quarantined.append(
                _quarantine_record(
                    bronze,
                    reason_codes=["CONTRACT_INVALID"],
                    issues=contract_issues,
                )
            )
            active.quarantined_events += 1
            continue
        if domain_issues:
            quarantined.append(
                _quarantine_record(
                    bronze,
                    reason_codes=["DOMAIN_INVALID"],
                    issues=[issue.code for issue in domain_issues],
                )
            )
            active.quarantined_events += 1
            continue
        prior_checksum = active.accepted_checksum_by_event_id.get(envelope.event_id)
        if prior_checksum is not None:
            if prior_checksum == envelope.payload_checksum:
                active.duplicate_deliveries += 1
                continue
            active.conflicting_event_ids += 1
            quarantined.append(
                _quarantine_record(
                    bronze,
                    reason_codes=["CONFLICTING_EVENT_ID"],
                    issues=["duplicate event_id with differing payload"],
                )
            )
            active.quarantined_events += 1
            continue
        active.accepted_checksum_by_event_id[envelope.event_id] = envelope.payload_checksum
        active.accepted_arrival_sequences.append(arrival_sequence)
        accepted.append(
            {
                "silver_schema_version": QUARANTINE_SCHEMA_VERSION,
                "bronze_arrival_sequence": arrival_sequence,
                "event_id": envelope.event_id,
                "event_type": envelope.event_type,
                "event_timestamp": envelope.event_timestamp,
                "ingestion_timestamp": envelope.ingestion_timestamp,
                "asset_id": envelope.asset_id,
                "payload": dict(envelope.payload),
                "lineage_id": envelope.lineage_id,
            }
        )
    return SilverProcessResult(
        accepted_records=accepted,
        quarantine_records=quarantined,
        state=active,
    )


def write_silver_products(
    output_directory: Path,
    result: SilverProcessResult,
    *,
    append_quarantine: bool = False,
) -> dict[str, Path]:
    silver_dir = output_directory / "silver"
    silver_dir.mkdir(parents=True, exist_ok=True)
    accepted_path = silver_dir / "accepted_events.jsonl"
    quarantine_path = silver_dir / "quarantine_events.jsonl"
    _write_jsonl(accepted_path, result.accepted_records, append=False)
    _write_jsonl(quarantine_path, result.quarantine_records, append=append_quarantine)
    state_path = silver_dir / "silver_state.json"
    state_path.write_text(
        json.dumps(result.state.to_dict(), indent=2, sort_keys=True), encoding="utf-8"
    )
    return {
        "accepted_events": accepted_path,
        "quarantine_events": quarantine_path,
        "silver_state": state_path,
    }


def load_silver_state(path: Path) -> SilverState:
    if not path.is_file():
        return SilverState()
    return SilverState.from_dict(json.loads(path.read_text(encoding="utf-8")))


def _domain_issues(envelope: StreamingEventEnvelope) -> list[Any]:
    payload = envelope.payload
    if envelope.event_type == StreamingEventType.EQUIPMENT_TELEMETRY.value:
        if "threshold_status" not in payload:
            payload = dict(payload)
            payload.setdefault("threshold_status", "normal")
        _, issues = TelemetryReading.from_mapping(payload)
        return issues
    if envelope.event_type == StreamingEventType.PRODUCTION_EVENT.value:
        _, issues = ProductionEvent.from_mapping(payload)
        return issues
    if envelope.event_type == StreamingEventType.QUALITY_OBSERVATION.value:
        _, issues = QualityObservation.from_mapping(payload)
        return issues
    return []


def _quarantine_record(
    bronze: dict[str, Any],
    *,
    reason_codes: list[str],
    issues: list[str],
) -> dict[str, Any]:
    return {
        "quarantine_schema_version": QUARANTINE_SCHEMA_VERSION,
        "bronze_arrival_sequence": bronze.get("bronze_arrival_sequence"),
        "reason_codes": reason_codes,
        "issues": issues,
        "envelope": bronze.get("envelope"),
        "delivery_flags": bronze.get("delivery_flags"),
    }


def _event_lateness_seconds(envelope: StreamingEventEnvelope) -> int:
    event_time = datetime.fromisoformat(envelope.event_timestamp.replace("Z", "+00:00"))
    ingestion_time = datetime.fromisoformat(envelope.ingestion_timestamp.replace("Z", "+00:00"))
    delta = ingestion_time.astimezone(UTC) - event_time.astimezone(UTC)
    return max(0, int(delta.total_seconds()))


def _write_jsonl(path: Path, records: list[dict[str, Any]], *, append: bool) -> None:
    mode = "a" if append else "w"
    with path.open(mode, encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True))
            handle.write("\n")

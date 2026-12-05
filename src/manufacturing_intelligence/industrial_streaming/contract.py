"""Versioned industrial streaming event envelope (UPGRADE-M06)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from manufacturing_intelligence.domain.conventions import INDUSTRIAL_DOMAIN_CONTRACT_VERSION

STREAMING_EVENT_CONTRACT_VERSION = "1.0.0"

GROUND_TRUTH_EVENT_TYPES = frozenset(
    {
        "ground_truth_label",
        "fault_label",
        "reliability_observation",
    }
)

OPERATIONAL_EVENT_TYPES = frozenset(
    {
        "equipment_telemetry",
        "production_event",
        "quality_observation",
    }
)


class EventContractError(ValueError):
    """Raised when an event envelope violates the streaming contract."""


class StreamingEventType(StrEnum):
    EQUIPMENT_TELEMETRY = "equipment_telemetry"
    PRODUCTION_EVENT = "production_event"
    QUALITY_OBSERVATION = "quality_observation"


@dataclass(frozen=True)
class StreamingEventEnvelope:
    event_id: str
    event_type: str
    schema_version: str
    event_timestamp: str
    ingestion_timestamp: str
    source_id: str
    asset_id: str
    sequence_number: int | None
    correlation_id: str
    lineage_id: str
    payload: Mapping[str, Any]
    payload_checksum: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id,
            "event_type": self.event_type,
            "schema_version": self.schema_version,
            "event_timestamp": self.event_timestamp,
            "ingestion_timestamp": self.ingestion_timestamp,
            "source_id": self.source_id,
            "asset_id": self.asset_id,
            "sequence_number": self.sequence_number,
            "correlation_id": self.correlation_id,
            "lineage_id": self.lineage_id,
            "payload": dict(self.payload),
            "payload_checksum": self.payload_checksum,
        }

    @classmethod
    def from_dict(cls, record: Mapping[str, Any]) -> StreamingEventEnvelope:
        issues = validate_envelope_dict(record)
        if issues:
            raise EventContractError("; ".join(issues))
        return cls(
            event_id=str(record["event_id"]),
            event_type=str(record["event_type"]),
            schema_version=str(record["schema_version"]),
            event_timestamp=str(record["event_timestamp"]),
            ingestion_timestamp=str(record["ingestion_timestamp"]),
            source_id=str(record["source_id"]),
            asset_id=str(record["asset_id"]),
            sequence_number=_optional_int(record.get("sequence_number")),
            correlation_id=str(record["correlation_id"]),
            lineage_id=str(record["lineage_id"]),
            payload=dict(record["payload"]),
            payload_checksum=str(record["payload_checksum"]),
        )


def canonical_payload_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def payload_checksum(payload: Mapping[str, Any]) -> str:
    digest = hashlib.sha256(canonical_payload_json(payload).encode("utf-8"))
    return digest.hexdigest()


def build_envelope(
    *,
    event_id: str,
    event_type: str,
    event_timestamp: str,
    ingestion_timestamp: str,
    source_id: str,
    asset_id: str,
    sequence_number: int | None,
    correlation_id: str,
    lineage_id: str,
    payload: Mapping[str, Any],
    schema_version: str = STREAMING_EVENT_CONTRACT_VERSION,
) -> StreamingEventEnvelope:
    checksum = payload_checksum(payload)
    envelope = StreamingEventEnvelope(
        event_id=event_id,
        event_type=event_type,
        schema_version=schema_version,
        event_timestamp=event_timestamp,
        ingestion_timestamp=ingestion_timestamp,
        source_id=source_id,
        asset_id=asset_id,
        sequence_number=sequence_number,
        correlation_id=correlation_id,
        lineage_id=lineage_id,
        payload=dict(payload),
        payload_checksum=checksum,
    )
    issues = validate_envelope(envelope)
    if issues:
        raise EventContractError("; ".join(issues))
    return envelope


def validate_envelope_dict(record: Mapping[str, Any]) -> list[str]:
    try:
        envelope = StreamingEventEnvelope(
            event_id=str(record.get("event_id", "")),
            event_type=str(record.get("event_type", "")),
            schema_version=str(record.get("schema_version", "")),
            event_timestamp=str(record.get("event_timestamp", "")),
            ingestion_timestamp=str(record.get("ingestion_timestamp", "")),
            source_id=str(record.get("source_id", "")),
            asset_id=str(record.get("asset_id", "")),
            sequence_number=_optional_int(record.get("sequence_number")),
            correlation_id=str(record.get("correlation_id", "")),
            lineage_id=str(record.get("lineage_id", "")),
            payload=dict(record.get("payload") or {}),
            payload_checksum=str(record.get("payload_checksum", "")),
        )
    except (TypeError, ValueError) as exc:
        return [f"envelope structure invalid: {exc}"]
    return validate_envelope(envelope)


def validate_envelope(envelope: StreamingEventEnvelope) -> list[str]:
    issues: list[str] = []
    required = (
        envelope.event_id,
        envelope.event_type,
        envelope.schema_version,
        envelope.event_timestamp,
        envelope.ingestion_timestamp,
        envelope.source_id,
        envelope.asset_id,
        envelope.correlation_id,
        envelope.lineage_id,
        envelope.payload_checksum,
    )
    if any(not str(value).strip() for value in required):
        issues.append("envelope missing required identity or timestamp fields")
    if envelope.schema_version != STREAMING_EVENT_CONTRACT_VERSION:
        issues.append(
            f"unsupported schema_version {envelope.schema_version}; "
            f"expected {STREAMING_EVENT_CONTRACT_VERSION}"
        )
    if envelope.event_type in GROUND_TRUTH_EVENT_TYPES:
        issues.append("ground-truth event types are excluded from operational streams")
    if envelope.event_type not in OPERATIONAL_EVENT_TYPES and envelope.event_type not in (
        "invalid_probe",
    ):
        issues.append(f"unsupported operational event_type: {envelope.event_type}")
    expected = payload_checksum(envelope.payload)
    if envelope.payload_checksum != expected:
        issues.append("payload_checksum does not match canonical payload hash")
    if envelope.sequence_number is not None and envelope.sequence_number < 0:
        issues.append("sequence_number must be non-negative when present")
    _ = INDUSTRIAL_DOMAIN_CONTRACT_VERSION  # lineage anchor for manifests
    return issues


def _optional_int(value: object) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return 1 if value else 0
    if isinstance(value, int):
        return value
    return int(str(value))

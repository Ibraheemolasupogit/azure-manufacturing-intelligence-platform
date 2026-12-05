"""Deterministic streaming replay with configurable delivery faults."""

from __future__ import annotations

import random
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from manufacturing_intelligence.industrial_streaming.config import SimulatorSettings
from manufacturing_intelligence.industrial_streaming.contract import (
    StreamingEventEnvelope,
    build_envelope,
)
from manufacturing_intelligence.industrial_streaming.sources import GovernedSourceEvent


@dataclass(frozen=True)
class SimulatedDelivery:
    envelope: StreamingEventEnvelope
    delivery_attempt_id: str
    simulated_send_index: int
    is_duplicate_delivery: bool
    is_late_arrival: bool
    is_out_of_order: bool
    is_invalid_probe: bool


def build_delivery_plan(
    events: list[GovernedSourceEvent],
    settings: SimulatorSettings,
) -> list[SimulatedDelivery]:
    rng = random.Random(settings.replay_seed)
    base: list[StreamingEventEnvelope] = [item.envelope for item in events]
    deliveries: list[StreamingEventEnvelope] = []
    for envelope in base:
        deliveries.append(envelope)
        if rng.random() < settings.duplicate_delivery_fraction:
            deliveries.append(envelope)
    if settings.out_of_order_fraction > 0 and len(deliveries) > 2:
        swaps = max(1, int(len(deliveries) * settings.out_of_order_fraction))
        for _ in range(swaps):
            left = rng.randrange(0, len(deliveries) - 1)
            right = left + 1
            deliveries[left], deliveries[right] = deliveries[right], deliveries[left]
    invalid_targets = _select_indices(rng, deliveries, settings.invalid_event_fraction)
    late_targets = _select_indices(rng, deliveries, settings.late_arrival_fraction)
    plan: list[SimulatedDelivery] = []
    seen_primary: set[str] = set()
    for index, envelope in enumerate(deliveries):
        is_duplicate = envelope.event_id in seen_primary
        seen_primary.add(envelope.event_id)
        is_invalid = index in invalid_targets
        is_late = index in late_targets
        adjusted = _adjust_envelope(
            envelope,
            is_invalid=is_invalid,
            is_late=is_late,
            late_offset_seconds=settings.late_arrival_offset_seconds,
        )
        out_of_order = (
            index > 0 and adjusted.event_timestamp < deliveries[index - 1].event_timestamp
        )
        plan.append(
            SimulatedDelivery(
                envelope=adjusted,
                delivery_attempt_id=f"del-{settings.replay_seed}-{index:05d}-{secrets.token_hex(3)}",
                simulated_send_index=index,
                is_duplicate_delivery=is_duplicate,
                is_late_arrival=is_late,
                is_out_of_order=out_of_order,
                is_invalid_probe=is_invalid,
            )
        )
    return _append_conflicting_payload_deliveries(plan, settings, rng)


def _append_conflicting_payload_deliveries(
    plan: list[SimulatedDelivery],
    settings: SimulatorSettings,
    rng: random.Random,
) -> list[SimulatedDelivery]:
    if settings.conflicting_payload_fraction <= 0 or not plan:
        return plan
    candidates = [item for item in plan if not item.is_invalid_probe]
    if not candidates:
        return plan
    count = max(1, int(len(candidates) * settings.conflicting_payload_fraction))
    count = min(count, len(candidates))
    selected = rng.sample(candidates, count)
    extended = list(plan)
    for item in selected:
        payload = dict(item.envelope.payload)
        if "measurement" in payload:
            payload["measurement"] = float(payload["measurement"]) + 100.0
        elif "produced_quantity" in payload:
            payload["produced_quantity"] = int(payload["produced_quantity"]) + 1
            payload["accepted_quantity"] = int(payload["accepted_quantity"]) + 1
        elif "measured_value" in payload:
            payload["measured_value"] = float(payload["measured_value"]) + 0.5
        else:
            payload["_conflict_marker"] = True
        conflict = build_envelope(
            event_id=item.envelope.event_id,
            event_type=item.envelope.event_type,
            event_timestamp=item.envelope.event_timestamp,
            ingestion_timestamp=item.envelope.ingestion_timestamp,
            source_id=item.envelope.source_id,
            asset_id=item.envelope.asset_id,
            sequence_number=(item.envelope.sequence_number or 0) + 1000,
            correlation_id=item.envelope.correlation_id,
            lineage_id=f"{item.envelope.lineage_id}:conflict",
            payload=payload,
        )
        extended.append(
            SimulatedDelivery(
                envelope=conflict,
                delivery_attempt_id=f"del-{settings.replay_seed}-conflict-{secrets.token_hex(3)}",
                simulated_send_index=len(extended),
                is_duplicate_delivery=True,
                is_late_arrival=False,
                is_out_of_order=False,
                is_invalid_probe=False,
            )
        )
    return extended


def micro_batches(plan: list[SimulatedDelivery], batch_size: int) -> list[list[SimulatedDelivery]]:
    if batch_size <= 0:
        return [plan]
    batches: list[list[SimulatedDelivery]] = []
    for start in range(0, len(plan), batch_size):
        batches.append(plan[start : start + batch_size])
    return batches


def _select_indices(rng: random.Random, items: list[Any], fraction: float) -> set[int]:
    if fraction <= 0 or not items:
        return set()
    count = max(1, int(len(items) * fraction))
    count = min(count, len(items))
    return set(rng.sample(range(len(items)), count))


def _adjust_envelope(
    envelope: StreamingEventEnvelope,
    *,
    is_invalid: bool,
    is_late: bool,
    late_offset_seconds: int,
) -> StreamingEventEnvelope:
    ingestion_timestamp = envelope.ingestion_timestamp
    payload = dict(envelope.payload)
    event_type = envelope.event_type
    if is_late:
        ingestion_timestamp = _add_seconds(ingestion_timestamp, late_offset_seconds)
    if is_invalid:
        return _corrupt_envelope(envelope, ingestion_timestamp=ingestion_timestamp)
    if is_late and ingestion_timestamp != envelope.ingestion_timestamp:
        return build_envelope(
            event_id=envelope.event_id,
            event_type=event_type,
            event_timestamp=envelope.event_timestamp,
            ingestion_timestamp=ingestion_timestamp,
            source_id=envelope.source_id,
            asset_id=envelope.asset_id,
            sequence_number=envelope.sequence_number,
            correlation_id=envelope.correlation_id,
            lineage_id=envelope.lineage_id,
            payload=payload,
        )
    return envelope


def _corrupt_envelope(
    envelope: StreamingEventEnvelope,
    *,
    ingestion_timestamp: str,
) -> StreamingEventEnvelope:
    """Envelope with intentionally wrong checksum for bronze quarantine testing."""
    return StreamingEventEnvelope(
        event_id=envelope.event_id,
        event_type=envelope.event_type,
        schema_version=envelope.schema_version,
        event_timestamp=envelope.event_timestamp,
        ingestion_timestamp=ingestion_timestamp,
        source_id=envelope.source_id,
        asset_id=envelope.asset_id,
        sequence_number=envelope.sequence_number,
        correlation_id=envelope.correlation_id,
        lineage_id=envelope.lineage_id,
        payload=dict(envelope.payload),
        payload_checksum="0" * 64,
    )


def _add_seconds(iso_timestamp: str, seconds: int) -> str:
    moment = datetime.fromisoformat(iso_timestamp.replace("Z", "+00:00"))
    adjusted = moment.astimezone(UTC) + timedelta(seconds=seconds)
    return adjusted.strftime("%Y-%m-%dT%H:%M:%SZ")

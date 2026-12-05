"""Append-only bronze persistence for raw streaming deliveries."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_streaming.contract import payload_checksum
from manufacturing_intelligence.industrial_streaming.simulator import SimulatedDelivery


@dataclass
class BronzeWriter:
    bronze_path: Path
    arrival_sequence: int = 0

    def append_deliveries(
        self,
        deliveries: list[SimulatedDelivery],
        *,
        replay_run_id: str,
        micro_batch_id: int,
    ) -> int:
        self.bronze_path.parent.mkdir(parents=True, exist_ok=True)
        appended = 0
        with self.bronze_path.open("a", encoding="utf-8") as handle:
            for delivery in deliveries:
                self.arrival_sequence += 1
                record = _bronze_record(
                    delivery,
                    arrival_sequence=self.arrival_sequence,
                    replay_run_id=replay_run_id,
                    micro_batch_id=micro_batch_id,
                )
                handle.write(json.dumps(record, sort_keys=True))
                handle.write("\n")
                appended += 1
            handle.flush()
            os.fsync(handle.fileno())
        return appended


def read_bronze_records(path: Path, *, start_sequence: int = 0) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            record = json.loads(line)
            if int(record.get("bronze_arrival_sequence", 0)) <= start_sequence:
                continue
            records.append(record)
    return records


def bronze_checksum(path: Path) -> str:
    if not path.is_file():
        return hashlib_empty_file_digest()
    return sha256_file(path)


def hashlib_empty_file_digest() -> str:
    import hashlib

    return hashlib.sha256(b"").hexdigest()


def _bronze_record(
    delivery: SimulatedDelivery,
    *,
    arrival_sequence: int,
    replay_run_id: str,
    micro_batch_id: int,
) -> dict[str, Any]:
    envelope = delivery.envelope.to_dict()
    measured_ms = int(time.perf_counter() * 1000)
    return {
        "bronze_arrival_sequence": arrival_sequence,
        "bronze_delivery_attempt_id": delivery.delivery_attempt_id,
        "replay_run_id": replay_run_id,
        "micro_batch_id": micro_batch_id,
        "simulated_send_index": delivery.simulated_send_index,
        "delivery_flags": {
            "duplicate_delivery": delivery.is_duplicate_delivery,
            "late_arrival": delivery.is_late_arrival,
            "out_of_order": delivery.is_out_of_order,
            "invalid_probe": delivery.is_invalid_probe,
        },
        "envelope": envelope,
        "envelope_checksum": payload_checksum(envelope),
        "processing_measured_ms": measured_ms,
    }

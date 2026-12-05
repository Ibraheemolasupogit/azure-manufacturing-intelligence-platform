"""Durable local checkpoint semantics for replay and recovery."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_streaming.silver import SilverState

CHECKPOINT_SCHEMA_VERSION = "1.0.0"


@dataclass
class StreamingCheckpoint:
    schema_version: str
    replay_run_id: str
    profile_version: str
    simulator_replay_seed: int
    streaming_event_contract_version: str
    source_inputs_fingerprint: str
    material_replay_config_fingerprint: str
    last_bronze_arrival_sequence: int
    micro_batches_completed: int
    bronze_checksum: str
    silver_state: SilverState
    interrupted: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "replay_run_id": self.replay_run_id,
            "profile_version": self.profile_version,
            "simulator_replay_seed": self.simulator_replay_seed,
            "streaming_event_contract_version": self.streaming_event_contract_version,
            "source_inputs_fingerprint": self.source_inputs_fingerprint,
            "material_replay_config_fingerprint": self.material_replay_config_fingerprint,
            "last_bronze_arrival_sequence": self.last_bronze_arrival_sequence,
            "micro_batches_completed": self.micro_batches_completed,
            "bronze_checksum": self.bronze_checksum,
            "silver_state": self.silver_state.to_dict(),
            "interrupted": self.interrupted,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> StreamingCheckpoint:
        return cls(
            schema_version=str(payload.get("schema_version", CHECKPOINT_SCHEMA_VERSION)),
            replay_run_id=str(payload["replay_run_id"]),
            profile_version=str(payload.get("profile_version", "")),
            simulator_replay_seed=int(payload.get("simulator_replay_seed", -1)),
            streaming_event_contract_version=str(
                payload.get("streaming_event_contract_version", "")
            ),
            source_inputs_fingerprint=str(payload.get("source_inputs_fingerprint", "")),
            material_replay_config_fingerprint=str(
                payload.get("material_replay_config_fingerprint", "")
            ),
            last_bronze_arrival_sequence=int(payload.get("last_bronze_arrival_sequence", 0)),
            micro_batches_completed=int(payload.get("micro_batches_completed", 0)),
            bronze_checksum=str(payload.get("bronze_checksum", "")),
            silver_state=SilverState.from_dict(payload.get("silver_state", {})),
            interrupted=bool(payload.get("interrupted", False)),
        )


def checkpoint_path(output_directory: Path) -> Path:
    return output_directory / "checkpoints" / "streaming_checkpoint.json"


def load_checkpoint(output_directory: Path) -> StreamingCheckpoint | None:
    path = checkpoint_path(output_directory)
    if not path.is_file():
        return None
    return StreamingCheckpoint.from_dict(json.loads(path.read_text(encoding="utf-8")))


def save_checkpoint(
    output_directory: Path,
    checkpoint: StreamingCheckpoint,
    *,
    partial: bool = False,
) -> Path:
    directory = checkpoint_path(output_directory).parent
    directory.mkdir(parents=True, exist_ok=True)
    target = checkpoint_path(output_directory)
    temp_path = target.with_suffix(".json.tmp")
    payload = checkpoint.to_dict()
    payload["partial_write"] = partial
    temp_path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    os.replace(temp_path, target)
    return target


def validate_checkpoint_integrity(output_directory: Path, bronze_path: Path) -> list[str]:
    from manufacturing_intelligence.industrial_streaming.recovery import (
        validate_bronze_checkpoint_alignment,
    )

    issues: list[str] = []
    checkpoint = load_checkpoint(output_directory)
    if checkpoint is None:
        return issues
    issues.extend(validate_bronze_checkpoint_alignment(bronze_path, checkpoint))
    path = checkpoint_path(output_directory)
    if path.is_file() and sha256_file(path) == "":
        issues.append("checkpoint file hash empty")
    return issues

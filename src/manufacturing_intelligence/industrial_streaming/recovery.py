"""Recovery semantics, resume guards, and canonical business checksums (M06A)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_streaming.checkpoint import (
    StreamingCheckpoint,
    checkpoint_path,
)
from manufacturing_intelligence.industrial_streaming.config import (
    IndustrialStreamingConfig,
    SimulatorSettings,
    SourcePaths,
)
from manufacturing_intelligence.industrial_streaming.contract import (
    STREAMING_EVENT_CONTRACT_VERSION,
)
from manufacturing_intelligence.industrial_streaming.silver import process_bronze_records

_RUNTIME_BRONZE_FIELDS: frozenset[str] = frozenset({"processing_measured_ms"})
_RUNTIME_SILVER_FIELDS: frozenset[str] = frozenset()


def bronze_arrival_count(bronze_path: Path) -> int:
    issues, records = read_bronze_records_validated(bronze_path)
    if issues:
        raise DataContractError("; ".join(issues))
    return len(records)


def read_bronze_records_validated(
    bronze_path: Path,
) -> tuple[list[str], list[dict[str, Any]]]:
    """Parse bronze JSONL; return issues and records (no partial trailing records)."""
    if not bronze_path.is_file():
        return [], []
    issues: list[str] = []
    records: list[dict[str, Any]] = []
    raw = bronze_path.read_text(encoding="utf-8")
    if not raw:
        return issues, records
    if not raw.endswith("\n"):
        issues.append("bronze file missing terminal newline; possible partial last record")
    for line_number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            issues.append(f"bronze line {line_number} is not valid JSON (partial write suspected)")
    return issues, records


def validate_bronze_checkpoint_alignment(
    bronze_path: Path,
    checkpoint: StreamingCheckpoint,
) -> list[str]:
    from manufacturing_intelligence.industrial_streaming.bronze import bronze_checksum

    issues: list[str] = []
    parse_issues, records = read_bronze_records_validated(bronze_path)
    issues.extend(parse_issues)
    if parse_issues:
        return issues
    count = len(records)
    if checkpoint.last_bronze_arrival_sequence != count:
        issues.append(
            "checkpoint arrival sequence "
            f"{checkpoint.last_bronze_arrival_sequence} != bronze record count {count}"
        )
    expected = bronze_checksum(bronze_path)
    if checkpoint.bronze_checksum and checkpoint.bronze_checksum != expected:
        issues.append("checkpoint bronze_checksum does not match bronze file bytes")
    return issues


def source_inputs_fingerprint(paths: SourcePaths) -> str:
    """Stable digest of governed source file bytes and row limits."""
    parts: list[str] = []
    for label, path in (
        ("telemetry_jsonl", paths.telemetry_jsonl),
        ("production_jsonl", paths.production_jsonl),
        ("quality_csv", paths.quality_csv),
    ):
        if path is not None and path.is_file():
            parts.append(f"{label}:{sha256_file(path)}")
        else:
            parts.append(f"{label}:absent")
    limits = paths.limits
    parts.append(
        f"limits:{limits.max_telemetry_rows}:{limits.max_production_rows}:{limits.max_quality_rows}"
    )
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()


def material_replay_config_fingerprint(simulator: SimulatorSettings) -> str:
    """Digest of simulator knobs that change the delivery plan."""
    canonical = json.dumps(
        {
            "micro_batch_size": simulator.micro_batch_size,
            "replay_rate_events_per_second": simulator.replay_rate_events_per_second,
            "duplicate_delivery_fraction": simulator.duplicate_delivery_fraction,
            "out_of_order_fraction": simulator.out_of_order_fraction,
            "late_arrival_fraction": simulator.late_arrival_fraction,
            "late_arrival_offset_seconds": simulator.late_arrival_offset_seconds,
            "invalid_event_fraction": simulator.invalid_event_fraction,
            "conflicting_payload_fraction": simulator.conflicting_payload_fraction,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def assert_resume_compatible(
    config: IndustrialStreamingConfig,
    checkpoint: StreamingCheckpoint,
    *,
    bronze_path: Path,
) -> None:
    if checkpoint.profile_version != config.profile_version:
        raise DataContractError(
            "Resume rejected: profile_version mismatch between checkpoint and config"
        )
    if checkpoint.simulator_replay_seed != config.simulator.replay_seed:
        raise DataContractError(
            "Resume rejected: simulator replay_seed mismatch between checkpoint and config"
        )
    expected_contract = STREAMING_EVENT_CONTRACT_VERSION
    if checkpoint.streaming_event_contract_version != expected_contract:
        raise DataContractError(
            "Resume rejected: streaming_event_contract_version mismatch "
            f"(checkpoint={checkpoint.streaming_event_contract_version!r}, "
            f"expected={expected_contract!r})"
        )
    expected_sources = source_inputs_fingerprint(config.sources)
    if checkpoint.source_inputs_fingerprint != expected_sources:
        raise DataContractError(
            "Resume rejected: governed source inputs fingerprint mismatch "
            "(source files or limits changed since checkpoint)"
        )
    expected_replay = material_replay_config_fingerprint(config.simulator)
    if checkpoint.material_replay_config_fingerprint != expected_replay:
        raise DataContractError(
            "Resume rejected: material replay configuration fingerprint mismatch"
        )
    issues = validate_bronze_checkpoint_alignment(bronze_path, checkpoint)
    if issues:
        raise DataContractError(
            "Resume rejected: bronze/checkpoint alignment failed: " + "; ".join(issues)
        )


def bronze_ahead_of_checkpoint_recovery_procedure() -> list[str]:
    """Operator steps when bronze durable records exceed the last checkpoint advance."""
    return [
        "Do not resume with a divergent bronze file.",
        "Either remove uncaptured bronze tail lines back to the checkpoint arrival count,",
        "or discard the output directory and rerun with overwrite (no --resume).",
        "Rerun validate-existing-run only after replay_outcome=completed and interrupted=false.",
    ]


def load_checkpoint_or_raise(output_directory: Path) -> StreamingCheckpoint:
    path = checkpoint_path(output_directory)
    if not path.is_file():
        raise DataContractError(f"Resume requires checkpoint at {path}")
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise DataContractError(f"Corrupted checkpoint JSON at {path}: {exc}") from exc
    if not isinstance(payload, dict) or "replay_run_id" not in payload:
        raise DataContractError(f"Corrupted checkpoint structure at {path}")
    return StreamingCheckpoint.from_dict(payload)


def build_terminal_dispositions(
    bronze_records: list[dict[str, Any]],
    silver_accepted: list[dict[str, Any]],
    quarantine_records: list[dict[str, Any]],
    silver_state: Any,
) -> dict[str, Any]:
    """Mutually exclusive silver terminal buckets (each bronze delivery accounted once)."""
    received = len(bronze_records)
    identical_duplicates = int(silver_state.duplicate_deliveries)
    conflicting = int(silver_state.conflicting_event_ids)
    reason_buckets: dict[str, int] = {}
    for record in quarantine_records:
        for code in record.get("reason_codes", []):
            if code == "CONFLICTING_EVENT_ID":
                continue
            reason_buckets[code] = reason_buckets.get(code, 0) + 1
    other_quarantined = sum(reason_buckets.values())
    accepted = len(silver_accepted)
    accounted = accepted + identical_duplicates + conflicting + other_quarantined
    return {
        "bronze_deliveries_received": received,
        "silver_accepted": accepted,
        "silver_identical_duplicates": identical_duplicates,
        "silver_conflicting_event_ids": conflicting,
        "silver_other_quarantined": other_quarantined,
        "silver_quarantine_reason_counts": dict(sorted(reason_buckets.items())),
        "accounted_deliveries": accounted,
        "balanced": accounted == received,
        "delivery_flags": {
            "late_arrival_observations": int(silver_state.late_events),
            "out_of_order_observations": int(silver_state.out_of_order_events),
        },
    }


def canonical_silver_accepted_checksum(accepted_records: list[dict[str, Any]]) -> str:
    canonical = [
        _strip_runtime_fields(record, _RUNTIME_SILVER_FIELDS) for record in accepted_records
    ]
    canonical.sort(
        key=lambda item: (item.get("event_id", ""), item.get("bronze_arrival_sequence", 0))
    )
    payload = json.dumps(canonical, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def canonical_gold_checksum(output_directory: Path) -> str:
    gold_dir = output_directory / "gold"
    parts: list[str] = []
    for name in (
        "observable_telemetry.jsonl",
        "production_summary.json",
        "quality_summary.json",
        "asset_event_counts.json",
        "freshness_indicators.json",
    ):
        path = gold_dir / name
        if not path.is_file():
            parts.append(f"{name}:missing")
            continue
        if name.endswith(".jsonl"):
            rows = []
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    row = json.loads(line)
                    rows.append(_strip_runtime_fields(row, _RUNTIME_BRONZE_FIELDS))
            rows.sort(key=lambda item: (item.get("timestamp", ""), item.get("sensor_event_id", "")))
            parts.append(f"{name}:{json.dumps(rows, sort_keys=True)}")
        else:
            parts.append(f"{name}:{path.read_text(encoding='utf-8')}")
    digest = hashlib.sha256("\n".join(parts).encode("utf-8"))
    return digest.hexdigest()


def reprocess_canonical_checksums(
    bronze_path: Path,
    silver_settings: Any,
) -> tuple[str, str]:
    from manufacturing_intelligence.industrial_streaming.bronze import read_bronze_records

    bronze_records = read_bronze_records(bronze_path)
    result = process_bronze_records(bronze_records, silver_settings)
    silver_ck = canonical_silver_accepted_checksum(result.accepted_records)
    return silver_ck, str(len(result.accepted_records))


def _strip_runtime_fields(record: dict[str, Any], fields: frozenset[str]) -> dict[str, Any]:
    return {key: value for key, value in record.items() if key not in fields}


def persistence_ordering_documentation() -> list[str]:
    return [
        "1. Bronze append for micro-batch (line-oriented JSONL, flush+fsync per batch).",
        "2. Checkpoint advance (atomic replace) with bronze_checksum, arrival count, "
        "source_inputs_fingerprint, material_replay_config_fingerprint, "
        "streaming_event_contract_version, profile_version, and simulator_replay_seed.",
        "3. Silver materialisation (full bronze replay; deterministic state).",
        "4. Gold materialisation (derived from silver accepted only).",
        "5. Observability report and medallion manifest publication.",
        "Interrupted: checkpoint interrupted=true after last completed bronze batch.",
        "Crash between step 1 and 2: resume is rejected (fail-closed); "
        + "; ".join(bronze_ahead_of_checkpoint_recovery_procedure()),
    ]

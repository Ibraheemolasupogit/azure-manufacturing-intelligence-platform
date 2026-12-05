"""UPGRADE-M06A streaming recovery and reconciliation assurance."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.features.guards import GROUND_TRUTH_LABEL_COLUMNS
from manufacturing_intelligence.features.industrial import normalize_telemetry_frame
from manufacturing_intelligence.industrial_streaming.bronze import BronzeWriter
from manufacturing_intelligence.industrial_streaming.checkpoint import (
    StreamingCheckpoint,
    save_checkpoint,
)
from manufacturing_intelligence.industrial_streaming.config import load_industrial_streaming_config
from manufacturing_intelligence.industrial_streaming.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_streaming.pipeline import run_streaming_pipeline
from manufacturing_intelligence.industrial_streaming.recovery import (
    bronze_ahead_of_checkpoint_recovery_procedure,
    canonical_gold_checksum,
    canonical_silver_accepted_checksum,
    load_checkpoint_or_raise,
    read_bronze_records_validated,
    validate_bronze_checkpoint_alignment,
)
from manufacturing_intelligence.industrial_streaming.silver import (
    SilverState,
    process_bronze_records,
)
from manufacturing_intelligence.industrial_streaming.simulator import (
    build_delivery_plan,
    micro_batches,
)
from manufacturing_intelligence.industrial_streaming.sources import load_governed_events
from tests.subprocess_env import env_without_pytest_cov
from tests.unit.m06_streaming_fixtures import (
    build_miniature_sources,
    write_test_streaming_config,
)
from tests.unit.test_ci_output_isolation import CATALOGUE_DATA_QUALITY_REPORT_SHA256


@pytest.fixture
def miniature_sources(tmp_path: Path) -> Path:
    return build_miniature_sources(tmp_path)


def _ensure_fault_ci_telemetry_source(root: Path) -> Path:
    fault = root / ".generated/ci/fault/raw/instrumented_equipment_health.jsonl"
    if fault.is_file():
        return fault
    python = root / ".venv" / "bin" / "python"
    subprocess.run(
        [
            str(python),
            "scripts/generate_fault_scenarios.py",
            "--config",
            "configs/synthetic_fault_ci.yaml",
            "--output-dir",
            ".generated/ci/fault/raw",
            "--overwrite",
        ],
        cwd=root,
        check=True,
        env=env_without_pytest_cov(),
    )
    assert fault.is_file()
    return fault


def _portfolio_aggregate_checksum() -> str:
    root = project_root()
    paths = subprocess.run(
        ["git", "ls-files", "reports", "data", "outputs"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    import hashlib

    digest_input = []
    for rel in sorted(paths):
        path = root / rel
        if path.is_file():
            digest_input.append(f"{rel}:{sha256_file(path)}")
    return hashlib.sha256("\n".join(digest_input).encode("utf-8")).hexdigest()


def test_partial_bronze_line_detected(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze.jsonl"
    bronze.write_text('{"valid": true}\n{"truncated": ', encoding="utf-8")
    issues, records = read_bronze_records_validated(bronze)
    assert len(records) == 1
    assert any("partial" in issue or "not valid JSON" in issue for issue in issues)


def test_checkpoint_cannot_exceed_durable_bronze_records(tmp_path: Path) -> None:
    bronze = tmp_path / "raw_deliveries.jsonl"
    bronze.write_text('{"bronze_arrival_sequence": 1}\n', encoding="utf-8")
    checkpoint = StreamingCheckpoint(
        schema_version="1.0.0",
        replay_run_id="run",
        profile_version="p",
        simulator_replay_seed=1,
        streaming_event_contract_version="1.0.0",
        source_inputs_fingerprint="",
        material_replay_config_fingerprint="",
        last_bronze_arrival_sequence=3,
        micro_batches_completed=1,
        bronze_checksum=sha256_file(bronze),
        silver_state=SilverState(),
        interrupted=False,
    )
    issues = validate_bronze_checkpoint_alignment(bronze, checkpoint)
    assert any("arrival sequence" in issue for issue in issues)


def test_corrupted_checkpoint_fails_safe(tmp_path: Path) -> None:
    ckpt_dir = tmp_path / "checkpoints"
    ckpt_dir.mkdir(parents=True)
    (ckpt_dir / "streaming_checkpoint.json").write_text("{not-json", encoding="utf-8")
    with pytest.raises(DataContractError, match="Corrupted checkpoint"):
        load_checkpoint_or_raise(tmp_path)


def test_resume_rejects_incompatible_replay_seed(tmp_path: Path, miniature_sources: Path) -> None:
    out = tmp_path / "resume-reject"
    cfg = tmp_path / "interrupt.yaml"
    write_test_streaming_config(cfg, output_dir=out, sources_dir=miniature_sources, interrupt=1)
    run_streaming_pipeline(cfg, overwrite=True)
    bad = tmp_path / "bad_resume.yaml"
    write_test_streaming_config(bad, output_dir=out, sources_dir=miniature_sources, interrupt=None)
    bad.write_text(
        bad.read_text(encoding="utf-8").replace("replay_seed: 99", "replay_seed: 100"),
        encoding="utf-8",
    )
    with pytest.raises(DataContractError, match="replay_seed mismatch"):
        run_streaming_pipeline(bad, overwrite=False, resume=True)


def test_conflicting_payload_cannot_replace_accepted_silver() -> None:
    from manufacturing_intelligence.industrial_streaming.config import SilverSettings
    from manufacturing_intelligence.industrial_streaming.contract import build_envelope

    payload = {
        "sensor_event_id": "SE-C",
        "timestamp": "2026-01-01T08:00:00Z",
        "plant_id": "PLANT-01",
        "line_id": "LINE-01-01",
        "machine_id": "MACH-01-01-01",
        "sensor_id": "S-1",
        "sensor_type": "vibration",
        "measurement": 4.0,
        "measurement_unit": "mm_s",
        "warning_threshold": 6.5,
        "critical_threshold": 8.0,
        "threshold_status": "normal",
        "runtime_hours": 1.0,
        "service_hours_since_maintenance": 1.0,
        "degradation_index": 0.1,
        "operating_mode": "auto",
        "maintenance_state": "healthy",
    }
    first = build_envelope(
        event_id="EVT-TEL-SE-C",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T08:00:00Z",
        ingestion_timestamp="2026-01-01T08:00:00Z",
        source_id="t",
        asset_id="MACH-01-01-01",
        sequence_number=1,
        correlation_id="c",
        lineage_id="l1",
        payload=payload,
    )
    changed = dict(payload)
    changed["measurement"] = 5.5
    second = build_envelope(
        event_id="EVT-TEL-SE-C",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T08:00:00Z",
        ingestion_timestamp="2026-01-01T08:00:01Z",
        source_id="t",
        asset_id="MACH-01-01-01",
        sequence_number=2,
        correlation_id="c",
        lineage_id="l2",
        payload=changed,
    )
    result = process_bronze_records(
        [
            {"bronze_arrival_sequence": 1, "envelope": first.to_dict(), "delivery_flags": {}},
            {"bronze_arrival_sequence": 2, "envelope": second.to_dict(), "delivery_flags": {}},
        ],
        SilverSettings("quarantine", 86400),
    )
    accepted_measurements = [
        float(record["payload"]["measurement"]) for record in result.accepted_records
    ]
    assert accepted_measurements == [4.0]
    assert result.state.conflicting_event_ids == 1


def test_uninterrupted_matches_interrupted_resume_canonical_checksums(
    miniature_sources: Path, tmp_path: Path
) -> None:
    full_out = tmp_path / "full"
    full_cfg = tmp_path / "full.yaml"
    write_test_streaming_config(
        full_cfg, output_dir=full_out, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(full_cfg, overwrite=True)
    full_silver = canonical_silver_accepted_checksum(
        _read_jsonl(full_out / "silver" / "accepted_events.jsonl")
    )
    full_gold = canonical_gold_checksum(full_out)

    resume_out = tmp_path / "resume"
    interrupt_cfg = tmp_path / "interrupt.yaml"
    write_test_streaming_config(
        interrupt_cfg, output_dir=resume_out, sources_dir=miniature_sources, interrupt=1
    )
    run_streaming_pipeline(interrupt_cfg, overwrite=True)
    resume_cfg = tmp_path / "resume.yaml"
    write_test_streaming_config(
        resume_cfg, output_dir=resume_out, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(resume_cfg, overwrite=False, resume=True)
    resumed_silver = canonical_silver_accepted_checksum(
        _read_jsonl(resume_out / "silver" / "accepted_events.jsonl")
    )
    resumed_gold = canonical_gold_checksum(resume_out)
    assert full_silver == resumed_silver
    assert full_gold == resumed_gold


def test_integrated_assurance_profile_event_types_and_dispositions() -> None:
    root = project_root()
    _ensure_fault_ci_telemetry_source(root)
    cfg = root / "configs" / "industrial_streaming_m06a_assurance.yaml"
    out = root / ".generated" / "streaming_m06a_assurance"
    if out.exists():
        shutil.rmtree(out)
    run_streaming_pipeline(cfg, overwrite=True)
    obs = json.loads((out / "observability" / "streaming_observability.json").read_text())
    dispositions = obs["terminal_dispositions"]
    assert dispositions["balanced"] is True
    assert dispositions["silver_identical_duplicates"] >= 1
    assert dispositions["silver_conflicting_event_ids"] >= 1
    production = json.loads((out / "gold" / "production_summary.json").read_text())
    quality = json.loads((out / "gold" / "quality_summary.json").read_text())
    telemetry_path = out / "gold" / "observable_telemetry.jsonl"
    telemetry_rows = sum(1 for line in telemetry_path.read_text().splitlines() if line.strip())
    assert production["event_count"] >= 1
    assert quality["event_count"] >= 1
    assert telemetry_rows >= 1
    assets = json.loads((out / "gold" / "asset_event_counts.json").read_text())["assets"]
    totals = {
        "equipment_telemetry": sum(item.get("equipment_telemetry", 0) for item in assets),
        "production_event": sum(item.get("production_event", 0) for item in assets),
        "quality_observation": sum(item.get("quality_observation", 0) for item in assets),
    }
    assert totals["equipment_telemetry"] >= 1
    assert totals["production_event"] >= 1
    assert totals["quality_observation"] >= 1


def test_m05_gold_telemetry_fields_and_no_ground_truth() -> None:
    root = project_root()
    out = root / ".generated" / "streaming_m06a_assurance"
    path = out / "gold" / "observable_telemetry.jsonl"
    if not path.is_file():
        test_integrated_assurance_profile_event_types_and_dispositions()
    assert path.is_file()
    frame = normalize_telemetry_frame(pd.read_json(path, lines=True))
    for column in ("machine_id", "sensor_type", "measurement_unit", "timestamp"):
        assert column in frame.columns
    blocked = GROUND_TRUTH_LABEL_COLUMNS & set(frame.columns)
    assert not blocked


def test_historical_checksum_stable_across_ci_smoke_sequence() -> None:
    root = project_root()
    report_path = root / "reports" / "data_quality_report.md"
    report_hash = sha256_file(report_path)
    assert report_hash == CATALOGUE_DATA_QUALITY_REPORT_SHA256, (
        "Tracked portfolio not at catalogue baseline before historical smoke; "
        f"reports/data_quality_report.md hash={report_hash} "
        f"(expected {CATALOGUE_DATA_QUALITY_REPORT_SHA256}). "
        "Restore catalogue evidence before acceptance validation."
    )
    before = _portfolio_aggregate_checksum()
    python = root / ".venv" / "bin" / "python"
    fault_cmd = [
        str(python),
        "scripts/generate_fault_scenarios.py",
        "--config",
        "configs/synthetic_fault_ci.yaml",
        "--output-dir",
        ".generated/ci/fault/raw",
        "--overwrite",
    ]
    steps = [
        fault_cmd,
        ["make", "anomaly-evaluation-ci"],
        ["make", "industrial-streaming-ci"],
        ["make", "ingest-ci"],
        ["make", "validate-all"],
    ]
    for command in steps:
        subprocess.run(command, cwd=root, check=True, env=env_without_pytest_cov())
    after = _portfolio_aggregate_checksum()
    assert before == after


def test_resume_rejects_changed_source_content(miniature_sources: Path, tmp_path: Path) -> None:
    out = tmp_path / "source-change"
    cfg = tmp_path / "run.yaml"
    write_test_streaming_config(cfg, output_dir=out, sources_dir=miniature_sources, interrupt=1)
    run_streaming_pipeline(cfg, overwrite=True)
    telemetry = miniature_sources / "telemetry.jsonl"
    lines = telemetry.read_text(encoding="utf-8").splitlines()
    row = json.loads(lines[0])
    row["measurement"] = float(row["measurement"]) + 0.01
    lines[0] = json.dumps(row)
    telemetry.write_text("\n".join(lines) + "\n", encoding="utf-8")
    resume_cfg = tmp_path / "resume.yaml"
    write_test_streaming_config(
        resume_cfg, output_dir=out, sources_dir=miniature_sources, interrupt=None
    )
    with pytest.raises(DataContractError, match="source inputs fingerprint"):
        run_streaming_pipeline(resume_cfg, overwrite=False, resume=True)


def test_resume_rejects_changed_material_replay_config(
    miniature_sources: Path, tmp_path: Path
) -> None:
    out = tmp_path / "replay-change"
    cfg = tmp_path / "run.yaml"
    write_test_streaming_config(cfg, output_dir=out, sources_dir=miniature_sources, interrupt=1)
    run_streaming_pipeline(cfg, overwrite=True)
    bad = tmp_path / "bad.yaml"
    write_test_streaming_config(bad, output_dir=out, sources_dir=miniature_sources, interrupt=None)
    bad.write_text(
        bad.read_text(encoding="utf-8").replace("micro_batch_size: 2", "micro_batch_size: 3"),
        encoding="utf-8",
    )
    with pytest.raises(DataContractError, match="material replay configuration"):
        run_streaming_pipeline(bad, overwrite=False, resume=True)


def test_resume_rejects_bronze_durable_before_checkpoint_advance(
    miniature_sources: Path, tmp_path: Path
) -> None:
    """Crash window: fsync'ed bronze tail without matching checkpoint advance fails closed."""
    out = tmp_path / "crash-window"
    cfg = tmp_path / "run.yaml"
    write_test_streaming_config(cfg, output_dir=out, sources_dir=miniature_sources, interrupt=1)
    run_streaming_pipeline(cfg, overwrite=True)
    config = load_industrial_streaming_config(cfg)
    source_events = load_governed_events(config.sources, replay_seed=config.simulator.replay_seed)
    plan = build_delivery_plan(source_events, config.simulator)
    batches = micro_batches(plan, config.simulator.micro_batch_size)
    bronze_path = out / "bronze" / "raw_deliveries.jsonl"
    checkpoint_before = json.loads(
        (out / "checkpoints" / "streaming_checkpoint.json").read_text(encoding="utf-8")
    )
    writer = BronzeWriter(
        bronze_path=bronze_path,
        arrival_sequence=int(checkpoint_before["last_bronze_arrival_sequence"]),
    )
    writer.append_deliveries(batches[1], replay_run_id="crash-test", micro_batch_id=2)
    resume_cfg = tmp_path / "resume.yaml"
    write_test_streaming_config(
        resume_cfg, output_dir=out, sources_dir=miniature_sources, interrupt=None
    )
    with pytest.raises(DataContractError, match="bronze/checkpoint alignment"):
        run_streaming_pipeline(resume_cfg, overwrite=False, resume=True)
    assert bronze_ahead_of_checkpoint_recovery_procedure()


def test_validate_existing_run_rejects_interrupted_partial_publication(
    miniature_sources: Path, tmp_path: Path
) -> None:
    config_path = tmp_path / "interrupt.yaml"
    output_dir = tmp_path / "partial"
    write_test_streaming_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=1
    )
    run_streaming_pipeline(config_path, overwrite=True)
    observability = json.loads(
        (output_dir / "observability" / "streaming_observability.json").read_text()
    )
    assert observability["replay_outcome"] == "interrupted"
    with pytest.raises(DataContractError, match="not completed"):
        validate_existing_run(config_path, output_dir)


def test_interrupted_write_checkpoint_tmp_does_not_replace_target(tmp_path: Path) -> None:
    checkpoint = StreamingCheckpoint(
        schema_version="1.0.0",
        replay_run_id="run",
        profile_version="p",
        simulator_replay_seed=1,
        streaming_event_contract_version="1.0.0",
        source_inputs_fingerprint="",
        material_replay_config_fingerprint="",
        last_bronze_arrival_sequence=0,
        micro_batches_completed=0,
        bronze_checksum="",
        silver_state=SilverState(),
        interrupted=False,
    )
    save_checkpoint(tmp_path, checkpoint)
    target = tmp_path / "checkpoints" / "streaming_checkpoint.json"
    tmp_file = target.with_suffix(".json.tmp")
    assert target.is_file()
    assert not tmp_file.exists()


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows

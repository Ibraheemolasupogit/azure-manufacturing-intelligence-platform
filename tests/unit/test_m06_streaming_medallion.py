"""UPGRADE-M06 streaming simulator and medallion data product tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from manufacturing_intelligence.features.industrial import normalize_telemetry_frame
from manufacturing_intelligence.industrial_streaming.config import load_industrial_streaming_config
from manufacturing_intelligence.industrial_streaming.contract import (
    GROUND_TRUTH_EVENT_TYPES,
    EventContractError,
    StreamingEventEnvelope,
    build_envelope,
    payload_checksum,
    validate_envelope,
)
from manufacturing_intelligence.industrial_streaming.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_streaming.pipeline import run_streaming_pipeline
from manufacturing_intelligence.industrial_streaming.simulator import build_delivery_plan
from manufacturing_intelligence.industrial_streaming.sources import load_governed_events
from tests.unit.m06_streaming_fixtures import (
    build_miniature_sources,
    write_test_streaming_config,
)


@pytest.fixture
def miniature_sources(tmp_path: Path) -> Path:
    return build_miniature_sources(tmp_path)


def _write_test_config(
    config_path: Path, *, output_dir: Path, sources_dir: Path, interrupt: int | None
) -> None:
    write_test_streaming_config(
        config_path,
        output_dir=output_dir,
        sources_dir=sources_dir,
        interrupt=interrupt,
    )


def test_event_contract_stable_identity_and_checksum() -> None:
    payload = {"sensor_event_id": "SE-1", "measurement": 1.0}
    first = build_envelope(
        event_id="EVT-TEL-SE-1",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T00:00:00Z",
        ingestion_timestamp="2026-01-01T00:00:01Z",
        source_id="test",
        asset_id="MACH-01-01-01",
        sequence_number=1,
        correlation_id="corr",
        lineage_id="lineage",
        payload=payload,
    )
    second = build_envelope(
        event_id="EVT-TEL-SE-1",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T00:00:00Z",
        ingestion_timestamp="2026-01-01T00:00:01Z",
        source_id="test",
        asset_id="MACH-01-01-01",
        sequence_number=1,
        correlation_id="corr",
        lineage_id="lineage",
        payload=payload,
    )
    assert first.event_id == second.event_id
    assert first.payload_checksum == second.payload_checksum == payload_checksum(payload)
    assert not validate_envelope(first)


def test_ground_truth_event_types_rejected_by_contract() -> None:
    payload = {"label": True}
    checksum = payload_checksum(payload)
    for event_type in GROUND_TRUTH_EVENT_TYPES:
        envelope = StreamingEventEnvelope(
            event_id="EVT-GT-1",
            event_type=event_type,
            schema_version="1.0.0",
            event_timestamp="2026-01-01T00:00:00Z",
            ingestion_timestamp="2026-01-01T00:00:01Z",
            source_id="test",
            asset_id="MACH-01-01-01",
            sequence_number=None,
            correlation_id="corr",
            lineage_id="lineage",
            payload=payload,
            payload_checksum=checksum,
        )
        assert any("ground-truth" in issue for issue in validate_envelope(envelope))
    with pytest.raises(EventContractError):
        build_envelope(
            event_id="EVT-GT-2",
            event_type="ground_truth_label",
            event_timestamp="2026-01-01T00:00:00Z",
            ingestion_timestamp="2026-01-01T00:00:01Z",
            source_id="test",
            asset_id="MACH-01-01-01",
            sequence_number=None,
            correlation_id="corr",
            lineage_id="lineage",
            payload=payload,
        )


def test_duplicate_and_conflicting_delivery_handling(
    miniature_sources: Path, tmp_path: Path
) -> None:
    config_path = tmp_path / "streaming.yaml"
    output_dir = tmp_path / "out"
    _write_test_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(config_path, overwrite=True)
    observability = json.loads(
        (output_dir / "observability" / "streaming_observability.json").read_text()
    )
    silver = observability["layers"]["silver"]
    assert silver["duplicate_deliveries"] >= 1
    reconciliation = observability["event_reconciliation"]
    assert reconciliation["silver_accounted"] == reconciliation["bronze_received"]


def test_checkpoint_restart_and_deterministic_replay(
    miniature_sources: Path, tmp_path: Path
) -> None:
    config_path = tmp_path / "streaming_interrupt.yaml"
    output_dir = tmp_path / "restart"
    _write_test_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=1
    )
    interrupted = run_streaming_pipeline(config_path, overwrite=True)
    assert interrupted.interrupted is True
    checkpoint = json.loads((output_dir / "checkpoints" / "streaming_checkpoint.json").read_text())
    assert checkpoint["interrupted"] is True
    _write_test_config(
        tmp_path / "streaming_resume.yaml",
        output_dir=output_dir,
        sources_dir=miniature_sources,
        interrupt=None,
    )
    assert interrupted.bronze_records_written < 4
    resumed = run_streaming_pipeline(
        tmp_path / "streaming_resume.yaml", overwrite=False, resume=True
    )
    assert resumed.interrupted is False
    assert resumed.silver_accepted >= interrupted.silver_accepted
    full_config = tmp_path / "streaming_full.yaml"
    _write_test_config(
        full_config, output_dir=tmp_path / "full", sources_dir=miniature_sources, interrupt=None
    )
    first_full = run_streaming_pipeline(full_config, overwrite=True)
    second_full = run_streaming_pipeline(full_config, overwrite=True)
    assert first_full.silver_accepted == second_full.silver_accepted
    assert resumed.silver_accepted == first_full.silver_accepted


def test_m05_telemetry_compatibility(miniature_sources: Path, tmp_path: Path) -> None:
    config_path = tmp_path / "streaming.yaml"
    output_dir = tmp_path / "gold"
    _write_test_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(config_path, overwrite=True)
    telemetry_path = output_dir / "gold" / "observable_telemetry.jsonl"
    frame = normalize_telemetry_frame(pd.read_json(telemetry_path, lines=True))
    assert "observation_value" in frame.columns
    assert "observation_time" in frame.columns
    assert "is_anomalous" not in frame.columns


def test_historical_portfolio_not_mutated(miniature_sources: Path, tmp_path: Path) -> None:
    repo_root = Path(__file__).resolve().parents[2]
    tracked_raw = repo_root / "data" / "raw"
    before = {
        path.name: path.stat().st_mtime_ns for path in tracked_raw.glob("*") if path.is_file()
    }
    config_path = tmp_path / "streaming.yaml"
    output_dir = tmp_path / "out"
    _write_test_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(config_path, overwrite=True)
    after = {path.name: path.stat().st_mtime_ns for path in tracked_raw.glob("*") if path.is_file()}
    assert before == after


def test_governed_source_event_ids_stable(miniature_sources: Path) -> None:
    from manufacturing_intelligence.industrial_streaming.config import SourceLimits, SourcePaths

    events = load_governed_events(
        SourcePaths(
            telemetry_jsonl=miniature_sources / "telemetry.jsonl",
            production_jsonl=miniature_sources / "production.jsonl",
            quality_csv=miniature_sources / "quality.csv",
            limits=SourceLimits(None, None, None),
        ),
        replay_seed=7,
    )
    ids = [event.envelope.event_id for event in events]
    assert len(set(ids)) == len(ids)
    assert ids == [
        "EVT-PROD-PE-TEST-1",
        "EVT-TEL-SE-001",
        "EVT-TEL-SE-002",
        "EVT-QC-QC-TEST-1",
    ]


def test_delivery_plan_includes_invalid_and_late_flags(miniature_sources: Path) -> None:
    from manufacturing_intelligence.industrial_streaming.config import (
        SimulatorSettings,
        SourceLimits,
        SourcePaths,
    )

    events = load_governed_events(
        SourcePaths(
            telemetry_jsonl=miniature_sources / "telemetry.jsonl",
            production_jsonl=None,
            quality_csv=None,
            limits=SourceLimits(10, None, None),
        ),
        replay_seed=3,
    )
    plan = build_delivery_plan(
        events,
        SimulatorSettings(
            replay_seed=3,
            micro_batch_size=2,
            replay_rate_events_per_second=0,
            duplicate_delivery_fraction=0.5,
            out_of_order_fraction=0.2,
            late_arrival_fraction=0.2,
            late_arrival_offset_seconds=400,
            invalid_event_fraction=0.2,
            conflicting_payload_fraction=0.0,
            interrupt_after_batches=None,
        ),
    )
    assert any(item.is_invalid_probe for item in plan)
    assert any(item.is_late_arrival for item in plan)


def test_validate_existing_run_passes(miniature_sources: Path, tmp_path: Path) -> None:
    config_path = tmp_path / "streaming.yaml"
    output_dir = tmp_path / "out"
    _write_test_config(
        config_path, output_dir=output_dir, sources_dir=miniature_sources, interrupt=None
    )
    run_streaming_pipeline(config_path, overwrite=True)
    validate_existing_run(config_path, output_dir)


def test_conflicting_event_id_quarantined() -> None:
    from manufacturing_intelligence.industrial_streaming.contract import build_envelope
    from manufacturing_intelligence.industrial_streaming.silver import (
        SilverSettings,
        process_bronze_records,
    )

    payload_a = {
        "sensor_event_id": "SE-X",
        "timestamp": "2026-01-01T08:00:00Z",
        "plant_id": "PLANT-01",
        "line_id": "LINE-01-01",
        "machine_id": "MACH-01-01-01",
        "sensor_id": "SENS-001",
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
    payload_b = dict(payload_a)
    payload_b["measurement"] = 9.9
    envelope_a = build_envelope(
        event_id="EVT-TEL-SE-X",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T08:00:00Z",
        ingestion_timestamp="2026-01-01T08:00:00Z",
        source_id="test",
        asset_id="MACH-01-01-01",
        sequence_number=1,
        correlation_id="c",
        lineage_id="l1",
        payload=payload_a,
    )
    envelope_b = build_envelope(
        event_id="EVT-TEL-SE-X",
        event_type="equipment_telemetry",
        event_timestamp="2026-01-01T08:00:00Z",
        ingestion_timestamp="2026-01-01T08:00:01Z",
        source_id="test",
        asset_id="MACH-01-01-01",
        sequence_number=2,
        correlation_id="c",
        lineage_id="l2",
        payload=payload_b,
    )
    bronze = [
        {"bronze_arrival_sequence": 1, "envelope": envelope_a.to_dict(), "delivery_flags": {}},
        {"bronze_arrival_sequence": 2, "envelope": envelope_b.to_dict(), "delivery_flags": {}},
    ]
    result = process_bronze_records(bronze, SilverSettings("quarantine", 86400))
    assert result.state.conflicting_event_ids == 1
    assert any(
        "CONFLICTING_EVENT_ID" in record["reason_codes"] for record in result.quarantine_records
    )


def test_repo_ci_config_loads() -> None:
    config = load_industrial_streaming_config(
        Path(__file__).resolve().parents[2] / "configs" / "industrial_streaming_ci.yaml"
    )
    assert config.paths.output_directory.name == "streaming"

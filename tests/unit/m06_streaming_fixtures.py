"""Shared miniature sources for M06/M06A streaming tests."""

from __future__ import annotations

import json
from pathlib import Path


def build_miniature_sources(tmp_path: Path) -> Path:
    telemetry = tmp_path / "telemetry.jsonl"
    production = tmp_path / "production.jsonl"
    quality = tmp_path / "quality.csv"
    rows = [
        {
            "sensor_event_id": "SE-001",
            "timestamp": "2026-01-01T08:00:00Z",
            "plant_id": "PLANT-01",
            "line_id": "LINE-01-01",
            "machine_id": "MACH-01-01-01",
            "sensor_id": "SENS-001",
            "sensor_type": "vibration",
            "measurement": 4.1,
            "measurement_unit": "mm_s",
            "warning_threshold": 6.5,
            "critical_threshold": 8.0,
            "threshold_status": "normal",
            "runtime_hours": 10.0,
            "service_hours_since_maintenance": 2.0,
            "degradation_index": 0.1,
            "operating_mode": "auto",
            "maintenance_state": "healthy",
        },
        {
            "sensor_event_id": "SE-002",
            "timestamp": "2026-01-01T09:00:00Z",
            "plant_id": "PLANT-01",
            "line_id": "LINE-01-01",
            "machine_id": "MACH-01-01-02",
            "sensor_id": "SENS-002",
            "sensor_type": "temperature",
            "measurement": 65.0,
            "measurement_unit": "celsius",
            "warning_threshold": 78.0,
            "critical_threshold": 90.0,
            "threshold_status": "normal",
            "runtime_hours": 11.0,
            "service_hours_since_maintenance": 3.0,
            "degradation_index": 0.2,
            "operating_mode": "auto",
            "maintenance_state": "healthy",
        },
    ]
    with telemetry.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row) + "\n")
    with production.open("w", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "event_id": "PE-TEST-1",
                    "event_timestamp": "2026-01-01T07:30:00Z",
                    "plant_id": "PLANT-01",
                    "production_line_id": "LINE-01-01",
                    "machine_id": "MACH-01-01-01",
                    "product_id": "PROD-001",
                    "production_order_id": "PO-1",
                    "batch_id": "BATCH-1",
                    "shift_id": "SHIFT-1",
                    "planned_quantity": 10,
                    "produced_quantity": 10,
                    "accepted_quantity": 9,
                    "rejected_quantity": 1,
                    "cycle_time_seconds": 50.0,
                    "target_cycle_time_seconds": 55,
                    "downtime_duration_minutes": 0,
                    "event_type": "production_run",
                    "operating_status": "running",
                }
            )
            + "\n"
        )
    quality.write_text(
        "inspection_id,inspection_timestamp,plant_id,line_id,machine_id,batch_id,product_id,"
        "quality_metric,sample_size,defective_units,measured_value,lower_specification_limit,"
        "upper_specification_limit,inspection_result,defect_category,severity\n"
        "QC-TEST-1,2026-01-01T10:00:00Z,PLANT-01,LINE-01-01,MACH-01-01-01,BATCH-1,PROD-001,"
        "diameter_mm,5,0,10.0,9.5,10.5,pass,,none\n",
        encoding="utf-8",
    )
    return tmp_path


def write_test_streaming_config(
    config_path: Path,
    *,
    output_dir: Path,
    sources_dir: Path,
    interrupt: int | None,
) -> None:
    text = f"""
industrial_streaming:
  profile_version: "test-m06"
  random_seed: 99
  output_directory: {output_dir}
  overwrite: true
  sources:
    telemetry_jsonl: {sources_dir / "telemetry.jsonl"}
    production_jsonl: {sources_dir / "production.jsonl"}
    quality_csv: {sources_dir / "quality.csv"}
    limits:
      max_telemetry_rows: null
      max_production_rows: null
      max_quality_rows: null
  simulator:
    replay_seed: 99
    micro_batch_size: 2
    replay_rate_events_per_second: 0
    duplicate_delivery_fraction: 1.0
    out_of_order_fraction: 0.1
    late_arrival_fraction: 0.0
    late_arrival_offset_seconds: 500
    invalid_event_fraction: 0.0
    conflicting_payload_fraction: 0.0
    interrupt_after_batches: {json.dumps(interrupt)}
  silver:
    late_arrival_policy: quarantine
    max_lateness_seconds: 86400
"""
    config_path.write_text(text.strip() + "\n", encoding="utf-8")

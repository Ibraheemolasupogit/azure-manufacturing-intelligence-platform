"""Deterministic lightweight upstream fixtures for M11/M11A integration tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from manufacturing_intelligence.common.hashing import sha256_file

MACHINE_ID = "MACH-01-01-01"
PLANT_ID = "PLANT-01"
LINE_ID = "LINE-01-01"
ANCHOR_TIME = "2026-01-03T08:00:00Z"
SENSOR_EVENT_ID = "FH-TEST-001"
EVAL_START = "2026-01-03T02:00:00Z"
EVAL_END = "2026-01-03T14:00:00Z"
REPORTING_WINDOW_ID = "m11-integration-test-window"


def _artefact_meta(path: Path) -> dict[str, Any]:
    data = path.read_bytes()
    return {
        "path": str(path.resolve()),
        "bytes": len(data),
        "sha256": sha256_file(path),
    }


def _write_json(path: Path, payload: dict[str, Any] | list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(row, sort_keys=True) for row in rows]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_integration_upstream(
    base: Path,
    *,
    populate_failure_risk: bool,
) -> dict[str, Path]:
    """Write minimal verified upstream trees for vertical slice integration tests."""
    fault_dir = base / "fault" / "raw"
    anomaly_dir = base / "anomaly"
    kpi_dir = base / "manufacturing_kpi"
    fr_dir = base / "failure_risk"

    telemetry_path = fault_dir / "instrumented_equipment_health.jsonl"
    _write_jsonl(
        telemetry_path,
        [
            {
                "sensor_event_id": SENSOR_EVENT_ID,
                "timestamp": ANCHOR_TIME,
                "plant_id": PLANT_ID,
                "line_id": LINE_ID,
                "machine_id": MACHINE_ID,
                "sensor_id": "SENS-TEMP",
                "sensor_type": "temperature",
                "measurement": 92.0,
                "measurement_unit": "celsius",
                "warning_threshold": 78.0,
                "critical_threshold": 90.0,
                "threshold_status": "critical",
                "runtime_hours": 8.0,
                "service_hours_since_maintenance": 80.0,
                "degradation_index": 0.9,
                "operating_mode": "production",
                "maintenance_state": "none",
            }
        ],
    )
    fault_manifest_path = fault_dir / "fault_generation_manifest.json"
    _write_json(
        fault_manifest_path,
        {
            "run_id": "fault-m11-integration-fixture",
            "fault_run_id": "fault-m11-integration-fixture",
        },
    )

    scores_path = anomaly_dir / "operational_anomaly_scores.jsonl"
    _write_jsonl(
        scores_path,
        [
            {
                "sensor_event_id": SENSOR_EVENT_ID,
                "scoring_regime": "operational",
                "combined_operational_flag": True,
                "robust_zscore_status": "operational_scored",
                "isolation_forest_status": "operational_scored",
            }
        ],
    )
    eval_features_path = anomaly_dir / "industrial_features_eval_partition.jsonl"
    _write_jsonl(
        eval_features_path,
        [{"sensor_event_id": SENSOR_EVENT_ID, "machine_id": MACHINE_ID}],
    )
    eval_report_path = anomaly_dir / "anomaly_evaluation_report.json"
    _write_json(eval_report_path, {"rows_evaluated": 1})
    anomaly_manifest_path = anomaly_dir / "anomaly_evaluation_manifest.json"
    _write_json(
        anomaly_manifest_path,
        {
            "run_id": "anomaly-m11-integration-fixture",
            "chronological_partition": {
                "evaluation_start": EVAL_START,
                "evaluation_end": EVAL_END,
                "train_start": "2026-01-01T02:00:00Z",
                "train_end": "2026-01-02T02:00:00Z",
                "calibration_start": "2026-01-02T08:00:00Z",
                "calibration_end": "2026-01-02T14:00:00Z",
                "time_field": "observation_time",
            },
            "artefacts": {
                "operational_anomaly_scores": _artefact_meta(scores_path),
                "eval_partition_features": _artefact_meta(eval_features_path),
                "evaluation_report": _artefact_meta(eval_report_path),
            },
        },
    )

    kpi_records_path = kpi_dir / "machine_kpi_records.jsonl"
    _write_jsonl(
        kpi_records_path,
        [
            {
                "machine_id": MACHINE_ID,
                "plant_id": PLANT_ID,
                "production_line_id": LINE_ID,
                "reporting_window_id": REPORTING_WINDOW_ID,
                "interval_id": f"{MACHINE_ID}-{REPORTING_WINDOW_ID}",
                "oee": 0.42,
                "evidence_class": "synthetic_assumed",
            }
        ],
    )
    for name, payload in {
        "kpi_validation_report.json": {"valid": True},
        "line_kpi_records.jsonl": [],
        "plant_kpi_records.jsonl": [],
    }.items():
        target = kpi_dir / name
        if name.endswith(".jsonl"):
            _write_jsonl(target, payload if isinstance(payload, list) else [])
        else:
            _write_json(target, payload if isinstance(payload, dict) else {})
    dashboard_dir = kpi_dir / "dashboard_tables"
    dashboard_dir.mkdir(parents=True, exist_ok=True)
    machine_summary = dashboard_dir / "machine_kpi_summary.csv"
    machine_summary.write_text("machine_id,oee\n", encoding="utf-8")
    production_time = kpi_dir / "production_time_evidence.jsonl"
    _write_jsonl(production_time, [{"machine_id": MACHINE_ID, "event": "shift"}])
    kpi_manifest_path = kpi_dir / "manufacturing_kpi_manifest.json"
    _write_json(
        kpi_manifest_path,
        {
            "run_id": "kpi-m11-integration-fixture",
            "artefacts": {
                "machine_kpi_records": _artefact_meta(kpi_records_path),
                "kpi_validation_report": _artefact_meta(kpi_dir / "kpi_validation_report.json"),
                "line_kpi_records": _artefact_meta(kpi_dir / "line_kpi_records.jsonl"),
                "plant_kpi_records": _artefact_meta(kpi_dir / "plant_kpi_records.jsonl"),
                "machine_kpi_dashboard_table": _artefact_meta(machine_summary),
                "production_time_evidence": _artefact_meta(production_time),
            },
        },
    )

    predictions_path = fr_dir / "predictions" / "failure_risk_predictions.jsonl"
    attrition_path = fr_dir / "reports" / "cohort_attrition.json"
    if populate_failure_risk:
        prediction_rows = [
            {
                "sensor_event_id": f"{SENSOR_EVENT_ID}-TEMP",
                "observation_time": ANCHOR_TIME,
                "machine_id": MACHINE_ID,
                "sensor_type": "temperature",
                "failure_risk_probability": 0.21,
            },
            {
                "sensor_event_id": f"{SENSOR_EVENT_ID}-VIB",
                "observation_time": ANCHOR_TIME,
                "machine_id": MACHINE_ID,
                "sensor_type": "vibration",
                "failure_risk_probability": 0.17,
            },
        ]
        _write_jsonl(predictions_path, prediction_rows)
        _write_json(attrition_path, {"evaluation_eligible_rows": 2, "train_eligible_rows": 2})
    else:
        predictions_path.parent.mkdir(parents=True, exist_ok=True)
        predictions_path.write_text("", encoding="utf-8")
        _write_json(attrition_path, {"evaluation_eligible_rows": 0, "train_eligible_rows": 0})

    reports_dir = fr_dir / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    for report_name in (
        "failure_risk_evaluation.json",
        "failure_risk_report.md",
        "model_comparison.json",
    ):
        target = reports_dir / report_name
        if report_name.endswith(".md"):
            target.write_text("# fixture\n", encoding="utf-8")
        else:
            _write_json(target, {"fixture": True})

    fr_manifest_path = fr_dir / "failure_risk_manifest.json"
    _write_json(
        fr_manifest_path,
        {
            "analytical_evidence": {
                "run_id": "frisk-m11-integration-fixture",
                "artefacts": {
                    "failure_risk_predictions": _artefact_meta(predictions_path),
                    "cohort_attrition": _artefact_meta(attrition_path),
                    "failure_risk_evaluation": _artefact_meta(
                        reports_dir / "failure_risk_evaluation.json"
                    ),
                    "failure_risk_report": _artefact_meta(reports_dir / "failure_risk_report.md"),
                    "model_comparison": _artefact_meta(reports_dir / "model_comparison.json"),
                },
            }
        },
    )

    return {
        "telemetry_path": telemetry_path,
        "fault_manifest_path": fault_manifest_path,
        "anomaly_output_directory": anomaly_dir,
        "manufacturing_kpi_output_directory": kpi_dir,
        "failure_risk_output_directory": fr_dir,
    }


def write_vertical_slice_test_config(
    tmp_path: Path,
    upstream: dict[str, Path],
    *,
    profile_version: str,
    populate_failure_risk: bool,
    prefer_kpi_coverage: bool = False,
) -> Path:
    output_dir = tmp_path / "industrial_vertical_slice"
    payload = {
        "industrial_vertical_slice": {
            "profile_version": profile_version,
            "output_directory": str(output_dir),
            "overwrite": True,
            "prediction_horizon_hours": 24.0,
            "write_markdown_report": False,
            "reporting_window": {
                "window_id": REPORTING_WINDOW_ID,
                "start_utc": "2026-01-01T00:00:00Z",
                "end_utc": EVAL_END,
            },
            "upstream": {
                "paths": {
                    "anomaly_output_directory": str(upstream["anomaly_output_directory"]),
                    "manufacturing_kpi_output_directory": str(
                        upstream["manufacturing_kpi_output_directory"]
                    ),
                    "failure_risk_output_directory": str(upstream["failure_risk_output_directory"]),
                    "telemetry_path": str(upstream["telemetry_path"]),
                    "fault_manifest_path": str(upstream["fault_manifest_path"]),
                }
            },
        }
    }
    if prefer_kpi_coverage:
        payload["industrial_vertical_slice"]["anchor_selection"] = {"prefer_kpi_coverage": True}
    config_path = tmp_path / "industrial_vertical_slice.yaml"
    config_path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    _ = populate_failure_risk  # upstream tree already encodes population
    return config_path

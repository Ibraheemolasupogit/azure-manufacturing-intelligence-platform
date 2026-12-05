"""Contract and referential validation for fault simulation outputs."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.data_generation.fault_simulation.config import FaultSimulationConfig
from manufacturing_intelligence.data_generation.fault_simulation.io import _sha256
from manufacturing_intelligence.data_generation.fault_simulation.schemas import FAULT_SCHEMAS
from manufacturing_intelligence.domain.logical_contracts import (
    FailureEvent,
    FaultObservation,
    MaintenanceEvent,
)
from manufacturing_intelligence.domain.logical_contracts_reliability import ReliabilityObservation


def validate_fault_datasets(
    output_dir: Path,
    config: FaultSimulationConfig,
    *,
    verify_manifest: bool = False,
    manifest: dict[str, Any] | None = None,
) -> None:
    machine_ids = frozenset(machine.machine_id for machine in config.catalog.machines)
    payloads = {
        name: _read_jsonl(output_dir / schema.filename) for name, schema in FAULT_SCHEMAS.items()
    }

    if verify_manifest:
        if manifest is None:
            manifest_path = output_dir / "fault_generation_manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        _verify_manifest_checksums(manifest, output_dir)

    _validate_telemetry(payloads["instrumented_equipment_health"], machine_ids)
    _validate_faults(payloads["fault_observations"], machine_ids)
    _validate_failures(payloads["failure_events"], payloads["fault_observations"], machine_ids)
    _validate_maintenance(payloads["maintenance_events"], machine_ids, payloads["failure_events"])
    _validate_reliability(payloads["reliability_observations"], machine_ids)
    _validate_labels(
        payloads["ground_truth_labels"],
        payloads["instrumented_equipment_health"],
        machine_ids,
    )


def _verify_manifest_checksums(manifest: dict[str, Any], output_dir: Path) -> None:
    outputs = manifest.get("outputs")
    if not isinstance(outputs, dict):
        raise DataContractError("manifest outputs missing")
    for dataset_name, metadata in outputs.items():
        if not isinstance(metadata, dict):
            raise DataContractError(f"invalid manifest metadata for {dataset_name}")
        rel_path = metadata.get("path")
        if not isinstance(rel_path, str):
            raise DataContractError(f"missing path for {dataset_name}")
        path = output_dir / Path(rel_path).name
        if not path.is_file():
            raise DataContractError(f"dataset file missing: {path.name}")
        if metadata.get("sha256") != _sha256(path):
            raise DataContractError(f"checksum mismatch for {dataset_name}")


def _validate_telemetry(rows: list[dict[str, Any]], machine_ids: frozenset[str]) -> None:
    previous_by_machine: dict[str, str] = {}
    for row in rows:
        machine_id = str(row["machine_id"])
        if machine_id not in machine_ids:
            raise DataContractError(f"telemetry references unknown machine {machine_id}")
        timestamp = str(row["timestamp"])
        if machine_id in previous_by_machine and timestamp < previous_by_machine[machine_id]:
            raise DataContractError("telemetry timestamps out of order for machine")
        previous_by_machine[machine_id] = timestamp
        if float(row["measurement"]) < 0:
            raise DataContractError("telemetry measurement must be non-negative")
        if float(row["runtime_hours"]) < 0:
            raise DataContractError("runtime_hours must be non-negative")
        if float(row["service_hours_since_maintenance"]) < 0:
            raise DataContractError("service_hours must be non-negative")


def _validate_faults(rows: list[dict[str, Any]], machine_ids: frozenset[str]) -> None:
    for row in rows:
        if str(row["machine_id"]) not in machine_ids:
            raise DataContractError("fault references unknown machine")
        if str(row["onset_at"]) > str(row["observed_at"]):
            raise DataContractError("fault onset must be on or before observed_at")
        FaultObservation(
            contract_version=str(row["contract_version"]),
            fault_id=str(row["fault_id"]),
            observed_at=str(row["observed_at"]),
            machine_id=str(row["machine_id"]),
            sensor_id=str(row["sensor_id"]) if row.get("sensor_id") else None,
            fault_class=row["fault_class"],
            description=str(row["description"]),
            confidence=float(row["confidence"]),
        )


def _validate_failures(
    rows: list[dict[str, Any]],
    faults: list[dict[str, Any]],
    machine_ids: frozenset[str],
) -> None:
    fault_ids = {str(row["fault_id"]) for row in faults}
    onset_by_machine = {str(row["machine_id"]): str(row["onset_at"]) for row in faults}
    for row in rows:
        machine_id = str(row["machine_id"])
        if machine_id not in machine_ids:
            raise DataContractError("failure references unknown machine")
        failed_at = str(row["failed_at"])
        if machine_id in onset_by_machine and failed_at < onset_by_machine[machine_id]:
            raise DataContractError("failure cannot precede fault onset")
        fault_id = row.get("fault_id")
        if fault_id and str(fault_id) not in fault_ids:
            raise DataContractError("failure references unknown fault")
        if int(row["downtime_minutes"]) < 0:
            raise DataContractError("downtime must be non-negative")
        FailureEvent(
            contract_version=str(row["contract_version"]),
            failure_id=str(row["failure_id"]),
            failed_at=failed_at,
            machine_id=machine_id,
            component_id=str(row["component_id"]) if row.get("component_id") else None,
            failure_mode=str(row["failure_mode"]),
            severity=row["severity"],
            downtime_minutes=int(row["downtime_minutes"]),
        )


def _validate_maintenance(
    rows: list[dict[str, Any]],
    machine_ids: frozenset[str],
    failures: list[dict[str, Any]],
) -> None:
    failure_ids = {str(row["failure_id"]) for row in failures}
    for row in rows:
        if str(row["machine_id"]) not in machine_ids:
            raise DataContractError("maintenance references unknown machine")
        downtime = int(row["downtime_minutes"])
        if downtime < 0:
            raise DataContractError("maintenance downtime must be non-negative")
        started = str(row["started_at"])
        completed = row.get("completed_at")
        if completed and str(completed) < started:
            raise DataContractError("maintenance completion before start")
        related = row.get("related_failure_id")
        if related and str(related) not in failure_ids:
            raise DataContractError("maintenance references unknown failure")
        MaintenanceEvent(
            contract_version=str(row["contract_version"]),
            maintenance_event_id=str(row["maintenance_event_id"]),
            machine_id=str(row["machine_id"]),
            event_type=row["event_type"],
            started_at=started,
            completed_at=str(completed) if completed else None,
            work_order_id=str(row["work_order_id"]),
            outcome=str(row["outcome"]),
        )


def _validate_reliability(rows: list[dict[str, Any]], machine_ids: frozenset[str]) -> None:
    for row in rows:
        if str(row["machine_id"]) not in machine_ids:
            raise DataContractError("reliability row references unknown machine")
        if str(row["observation_start"]) > str(row["observation_end"]):
            raise DataContractError("observation window invalid")
        exposure = float(row["operational_exposure_hours"])
        if exposure < 0:
            raise DataContractError("exposure must be non-negative")
        ReliabilityObservation(
            contract_version=str(row["contract_version"]),
            observation_id=str(row["observation_id"]),
            machine_id=str(row["machine_id"]),
            observation_start=str(row["observation_start"]),
            observation_end=str(row["observation_end"]),
            prediction_time=str(row["prediction_time"]),
            failed_during_window=bool(row["failed_during_window"]),
            right_censored=bool(row["right_censored"]),
            operational_exposure_hours=exposure,
            event_time=str(row["event_time"]) if row.get("event_time") else None,
            time_to_failure_hours=_optional_float(row.get("time_to_failure_hours")),
            failure_id=str(row["failure_id"]) if row.get("failure_id") else None,
            maintenance_count=int(row["maintenance_count"]),
        )
        if bool(row["failed_during_window"]) == bool(row["right_censored"]):
            raise DataContractError("failed_during_window and right_censored must differ")
        if bool(row["right_censored"]):
            if row.get("event_time"):
                raise DataContractError("censored reliability rows must not fabricate event_time")
            if row.get("time_to_failure_hours") not in ("", None):
                raise DataContractError("censored reliability rows must not set TTF")
            if row.get("failure_id"):
                raise DataContractError("censored reliability rows must not reference failure_id")


def _validate_labels(
    rows: list[dict[str, Any]],
    telemetry: list[dict[str, Any]],
    machine_ids: frozenset[str],
) -> None:
    telemetry_ids = {str(row["sensor_event_id"]) for row in telemetry}
    for row in rows:
        sensor_event_id = str(row["sensor_event_id"])
        if sensor_event_id not in telemetry_ids:
            raise DataContractError("label references missing telemetry row")
        if str(row["machine_id"]) not in machine_ids:
            raise DataContractError("label references unknown machine")
        if str(row["observation_time"]) != str(row["prediction_time"]):
            raise DataContractError(
                "point-in-time labels require prediction_time == observation_time"
            )
        forbidden = {"measurement", "threshold_status", "degradation_index", "sensor_type"}
        if forbidden.intersection(row.keys()):
            raise DataContractError("labels must not duplicate observable telemetry features")
        censored = bool(row["right_censored"])
        event_time = str(row.get("event_time") or "")
        if censored:
            if event_time:
                raise DataContractError("censored labels must not fabricate event_time")
            if row.get("time_to_failure_hours") not in ("", None):
                raise DataContractError("censored labels must not set time_to_failure_hours")
            if row.get("remaining_useful_life_hours") not in ("", None):
                raise DataContractError("censored labels must not set RUL")
            if bool(row["failure_observed_by_prediction_time"]):
                raise DataContractError("censored labels cannot mark failure observed")
        else:
            if not event_time:
                raise DataContractError("failing-asset labels require event_time")
        for field in ("time_to_failure_hours", "remaining_useful_life_hours"):
            value = row.get(field)
            if value in ("", None):
                continue
            if isinstance(value, bool):
                raise DataContractError(f"{field} must be numeric when set")
            if not isinstance(value, (int, float, str)):
                raise DataContractError(f"{field} must be numeric when set")
            numeric = float(value)
            if numeric < 0:
                raise DataContractError(f"{field} must be non-negative when set")
        if (
            event_time
            and str(row["observation_time"]) < event_time
            and bool(row["failure_observed_by_prediction_time"])
        ):
            raise DataContractError("failure_observed requires observation at or after event")
        if (
            event_time
            and row.get("time_to_failure_hours") not in ("", None)
            and str(row["label_available_time"]) < event_time
        ):
            raise DataContractError(
                "TTF/RUL labels require label_available_time on or after event_time"
            )
        if bool(row["failure_observed_by_prediction_time"]) and (
            not event_time or str(row["label_available_time"]) < event_time
        ):
            raise DataContractError(
                "observed failure labels require label_available_time on or after event_time"
            )


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        raise DataContractError(f"Missing dataset: {path}")
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                payload = json.loads(line)
                if isinstance(payload, dict):
                    rows.append(payload)
    return rows


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)


def _parse_ts(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value)

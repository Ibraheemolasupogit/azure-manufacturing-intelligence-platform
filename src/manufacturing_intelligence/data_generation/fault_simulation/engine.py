"""Scenario engine for industrial fault, failure, and maintenance simulation."""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.data_generation.fault_simulation.config import (
    FaultSimulationConfig,
    assert_output_path_allowed,
    default_output_dir,
    load_fault_config,
)
from manufacturing_intelligence.data_generation.fault_simulation.io import (
    GeneratedFaultDataset,
    ensure_can_write,
    write_fault_run,
)
from manufacturing_intelligence.data_generation.fault_simulation.label_temporal import (
    derive_point_label_temporal_semantics,
)
from manufacturing_intelligence.data_generation.fault_simulation.schemas import TRAJECTORY_KEYS
from manufacturing_intelligence.data_generation.fault_simulation.semantics import (
    compute_asset_dispositions,
    reconcile_disposition_counts,
)
from manufacturing_intelligence.data_generation.fault_simulation.validation import (
    validate_fault_datasets,
)
from manufacturing_intelligence.domain.conventions import INDUSTRIAL_DOMAIN_CONTRACT_VERSION

JsonRecord = dict[str, Any]

SENSOR_ORDER = ("vibration", "temperature")


@dataclass(frozen=True)
class MachinePlan:
    machine_id: str
    plant_id: str
    line_id: str
    trajectory: str
    failure_day_offset: int | None
    failure_hour: int | None
    preventive_day_offset: int | None
    drift_sensor: str | None
    intermittent: bool


@dataclass(frozen=True)
class FaultGenerationResult:
    run_id: str
    output_dir: Path
    datasets: tuple[GeneratedFaultDataset, ...]
    manifest_path: Path
    summary_path: Path
    statistics: dict[str, Any]


def generate_fault_scenarios(
    *,
    config_path: Path | None = None,
    output_dir: Path | None = None,
    overwrite: bool | None = None,
) -> FaultGenerationResult:
    config = load_fault_config(config_path)
    out_dir = output_dir or default_output_dir()
    assert_output_path_allowed(out_dir)
    overwrite_enabled = config.overwrite_existing if overwrite is None else overwrite
    ensure_can_write(out_dir, overwrite_enabled)
    out_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(config.random_seed)
    run_id = _build_run_id(config)
    machine_plans = _assign_machine_plans(config, rng)

    telemetry: list[JsonRecord] = []
    faults: list[JsonRecord] = []
    failures: list[JsonRecord] = []
    maintenance: list[JsonRecord] = []
    labels: list[JsonRecord] = []

    fault_counter = 1
    failure_counter = 1
    maintenance_counter = 1
    event_counter = 1

    machine_runtime: dict[str, float] = {plan.machine_id: 0.0 for plan in machine_plans}
    machine_service_hours: dict[str, float] = {plan.machine_id: 80.0 for plan in machine_plans}
    machine_health: dict[str, float] = {
        plan.machine_id: rng.uniform(0.08, 0.35) for plan in machine_plans
    }
    failure_record_by_machine: dict[str, JsonRecord] = {}
    fault_onset_by_machine: dict[str, str] = {}
    active_fault_category: dict[str, str] = {}
    failed_machines: set[str] = set()

    for plan in machine_plans:
        active_fault_category[plan.machine_id] = "normal_operation"
        if plan.trajectory == "preventive_maintenance" and plan.preventive_day_offset is not None:
            _append_preventive_maintenance(
                maintenance,
                maintenance_counter,
                plan,
                config,
                plan.preventive_day_offset,
            )
            maintenance_counter += 1
            machine_service_hours[plan.machine_id] = 12.0

    for day_offset in range(config.days):
        current_date = config.start_date + timedelta(days=day_offset)
        for plan in sorted(machine_plans, key=lambda item: item.machine_id):
            in_recovery = _in_post_maintenance_recovery(plan, config, day_offset, maintenance)

            for reading_index in range(config.readings_per_machine_day):
                hour = 2 + reading_index * (20 // max(config.readings_per_machine_day, 1))
                timestamp = _timestamp(current_date, hour)
                failed_today = plan.machine_id in failed_machines

                if not failed_today:
                    machine_health[plan.machine_id] = _advance_health(
                        config,
                        rng,
                        plan,
                        machine_health[plan.machine_id],
                        day_offset,
                        reading_index,
                        in_recovery,
                    )

                for sensor_type in SENSOR_ORDER:
                    measurement, threshold_status, degradation = _simulate_measurement(
                        config,
                        rng,
                        plan,
                        sensor_type,
                        machine_health[plan.machine_id],
                        day_offset,
                        reading_index,
                        failed_today,
                        in_recovery,
                    )
                    thresholds = (
                        config.vibration if sensor_type == "vibration" else config.temperature
                    )
                    machine_runtime[plan.machine_id] += 8.0
                    runtime_hours = round(machine_runtime[plan.machine_id], 2)
                    service_hours = round(machine_service_hours[plan.machine_id], 2)

                    sensor_event_id = f"FH-{event_counter:06d}"
                    event_counter += 1
                    record = {
                        "sensor_event_id": sensor_event_id,
                        "timestamp": timestamp,
                        "plant_id": plan.plant_id,
                        "line_id": plan.line_id,
                        "machine_id": plan.machine_id,
                        "sensor_id": f"SENS-{plan.machine_id}-{sensor_type.upper()}",
                        "sensor_type": sensor_type,
                        "measurement": measurement,
                        "measurement_unit": thresholds.unit,
                        "warning_threshold": thresholds.warning,
                        "critical_threshold": thresholds.critical,
                        "threshold_status": threshold_status,
                        "runtime_hours": runtime_hours,
                        "service_hours_since_maintenance": service_hours,
                        "degradation_index": degradation,
                        "operating_mode": "production"
                        if reading_index % 2 == 0 and not failed_today
                        else "standby",
                        "maintenance_state": _maintenance_state(threshold_status, failed_today),
                    }
                    telemetry.append(record)

                    label_row = _build_label_row(
                        config,
                        plan,
                        record,
                        failed_today,
                        failure_record_by_machine.get(plan.machine_id),
                        fault_onset_by_machine.get(plan.machine_id),
                        active_fault_category[plan.machine_id],
                        in_recovery,
                    )
                    labels.append(label_row)

                if (
                    not failed_today
                    and machine_health[plan.machine_id] >= 0.52
                    and plan.machine_id not in fault_onset_by_machine
                ):
                    category = _fault_category_for_plan(plan)
                    onset_at = timestamp
                    fault_onset_by_machine[plan.machine_id] = onset_at
                    active_fault_category[plan.machine_id] = category
                    fault_id = f"FLT-{fault_counter:06d}"
                    fault_counter += 1
                    faults.append(
                        {
                            "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
                            "fault_id": fault_id,
                            "observed_at": timestamp,
                            "machine_id": plan.machine_id,
                            "sensor_id": f"SENS-{plan.machine_id}-{_primary_sensor(plan).upper()}",
                            "fault_class": _fault_class(category),
                            "fault_category": category,
                            "severity": _severity(machine_health[plan.machine_id]),
                            "description": f"Simulated {category.replace('_', ' ')}",
                            "confidence": round(
                                min(0.98, 0.55 + machine_health[plan.machine_id] * 0.4), 3
                            ),
                            "onset_at": onset_at,
                        }
                    )

                if (
                    not failed_today
                    and plan.failure_day_offset == day_offset
                    and plan.failure_hour == hour
                    and plan.machine_id not in failure_record_by_machine
                    and plan.trajectory != "normal_censored"
                    and plan.trajectory != "preventive_maintenance"
                ):
                    if plan.machine_id not in fault_onset_by_machine:
                        category = _fault_category_for_plan(plan)
                        onset_at = timestamp
                        fault_onset_by_machine[plan.machine_id] = onset_at
                        active_fault_category[plan.machine_id] = category
                        fault_id = f"FLT-{fault_counter:06d}"
                        fault_counter += 1
                        faults.append(
                            {
                                "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
                                "fault_id": fault_id,
                                "observed_at": timestamp,
                                "machine_id": plan.machine_id,
                                "sensor_id": f"SENS-{plan.machine_id}-"
                                f"{_primary_sensor(plan).upper()}",
                                "fault_class": _fault_class(category),
                                "fault_category": category,
                                "severity": "critical",
                                "description": f"Simulated abrupt {category.replace('_', ' ')}",
                                "confidence": 0.92,
                                "onset_at": onset_at,
                            }
                        )
                    fault_id = str(faults[-1]["fault_id"]) if faults else ""
                    failure_id = f"FAL-{failure_counter:06d}"
                    failure_counter += 1
                    downtime = rng.randint(45, 240)
                    failure_row = {
                        "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
                        "failure_id": failure_id,
                        "failed_at": timestamp,
                        "machine_id": plan.machine_id,
                        "component_id": f"COMP-{plan.machine_id}-DRIVE",
                        "failure_mode": _failure_mode(plan.trajectory),
                        "severity": "critical"
                        if plan.trajectory in {"abrupt_failure", "overheating"}
                        else "major",
                        "downtime_minutes": downtime,
                        "fault_id": fault_id,
                    }
                    failures.append(failure_row)
                    failure_record_by_machine[plan.machine_id] = failure_row
                    failed_machines.add(plan.machine_id)
                    active_fault_category[plan.machine_id] = "equipment_failure"
                    _append_corrective_maintenance(
                        maintenance,
                        maintenance_counter,
                        plan,
                        config,
                        timestamp,
                        failure_id,
                        downtime,
                    )
                    maintenance_counter += 1
                    machine_service_hours[plan.machine_id] = 8.0

    reliability = _build_reliability_observations(
        config,
        machine_plans,
        failure_record_by_machine,
        maintenance,
        machine_runtime,
    )

    statistics = _summarise_run(
        config,
        machine_plans,
        telemetry,
        faults,
        failures,
        maintenance,
        reliability,
        labels,
    )

    written = write_fault_run(
        out_dir,
        config,
        run_id,
        {
            "instrumented_equipment_health": telemetry,
            "fault_observations": faults,
            "failure_events": failures,
            "maintenance_events": maintenance,
            "reliability_observations": reliability,
            "ground_truth_labels": labels,
        },
        statistics,
    )
    validate_fault_datasets(out_dir, config)
    return FaultGenerationResult(
        run_id=run_id,
        output_dir=out_dir,
        datasets=written.datasets,
        manifest_path=written.manifest_path,
        summary_path=written.summary_path,
        statistics=statistics,
    )


def validate_fault_generation_run(output_dir: Path | None = None) -> None:
    out_dir = output_dir or default_output_dir()
    manifest_path = out_dir / "fault_generation_manifest.json"
    if not manifest_path.is_file():
        raise DataContractError(f"Missing fault generation manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("status") != "success":
        raise DataContractError("fault_generation_manifest.status must be success")
    config_rel = manifest.get("configuration_path")
    if not isinstance(config_rel, str):
        raise DataContractError("fault_generation_manifest.configuration_path required")
    config_path = project_root() / config_rel
    if not config_path.is_file():
        raise DataContractError(f"Configuration file missing: {config_rel}")
    config = load_fault_config(config_path)
    validate_fault_datasets(out_dir, config, verify_manifest=True, manifest=manifest)


def _assign_machine_plans(
    config: FaultSimulationConfig,
    rng: random.Random,
) -> list[MachinePlan]:
    trajectories = list(config.trajectory_weights.keys())
    weights = [config.trajectory_weights[key] for key in trajectories]
    machines = sorted(config.catalog.machines, key=lambda machine: machine.machine_id)
    plans: list[MachinePlan] = []
    for index, machine in enumerate(machines):
        if config.assignment_strategy == "round_robin":
            trajectory = TRAJECTORY_KEYS[index % len(TRAJECTORY_KEYS)]
        else:
            trajectory = rng.choices(trajectories, weights=weights, k=1)[0]
        failure_day = None
        failure_hour = None
        preventive_day = None
        drift_sensor = None
        intermittent = trajectory == "intermittent_fault"

        if trajectory in {
            "gradual_degradation",
            "abrupt_failure",
            "overheating",
            "abnormal_vibration",
            "sensor_drift",
            "intermittent_fault",
        }:
            fraction = rng.uniform(
                config.gradual_failure_day_fraction_min,
                config.gradual_failure_day_fraction_max,
            )
            failure_day = int((config.days - 1) * fraction)
            failure_hour = 2 + (index % config.readings_per_machine_day) * 4
        if trajectory == "preventive_maintenance":
            preventive_day = max(0, config.days // 2 - 1 + (index % 2))

        if trajectory == "sensor_drift":
            drift_sensor = rng.choice(SENSOR_ORDER)

        plans.append(
            MachinePlan(
                machine_id=machine.machine_id,
                plant_id=machine.plant_id,
                line_id=machine.line_id,
                trajectory=trajectory,
                failure_day_offset=failure_day,
                failure_hour=failure_hour,
                preventive_day_offset=preventive_day,
                drift_sensor=drift_sensor,
                intermittent=intermittent,
            )
        )
    return plans


def _advance_health(
    config: FaultSimulationConfig,
    rng: random.Random,
    plan: MachinePlan,
    current: float,
    day_offset: int,
    reading_index: int,
    in_recovery: bool,
) -> float:
    if in_recovery:
        return max(0.05, current - 0.08)
    if plan.trajectory == "normal_censored":
        return min(0.45, max(0.05, current + rng.uniform(-0.04, 0.05)))
    if plan.trajectory == "preventive_maintenance":
        return min(0.42, max(0.06, current + rng.uniform(-0.03, 0.04)))
    if plan.trajectory == "gradual_degradation":
        progress = (day_offset + reading_index * 0.1) / max(config.days, 1)
        return min(0.98, 0.12 + progress * 0.9 + rng.uniform(-0.02, 0.02))
    if plan.trajectory == "abrupt_failure":
        if plan.failure_day_offset is not None and day_offset < plan.failure_day_offset:
            return min(0.4, current + rng.uniform(-0.03, 0.04))
        if plan.failure_day_offset is not None and day_offset == plan.failure_day_offset:
            return 0.97
        return current
    if plan.trajectory in {"overheating", "abnormal_vibration"}:
        progress = (day_offset + reading_index * 0.12) / max(config.days, 1)
        return min(0.96, 0.15 + progress * 0.85)
    if plan.trajectory == "sensor_drift":
        return min(0.75, 0.2 + day_offset * 0.04 + rng.uniform(-0.02, 0.03))
    if plan.trajectory == "intermittent_fault":
        spike = config.intermittent_spike_probability
        if rng.random() < spike:
            return min(0.9, current + rng.uniform(0.2, 0.35))
        return max(0.1, current - 0.06)
    return current


def _simulate_measurement(
    config: FaultSimulationConfig,
    rng: random.Random,
    plan: MachinePlan,
    sensor_type: str,
    health: float,
    day_offset: int,
    reading_index: int,
    failed_today: bool,
    in_recovery: bool,
) -> tuple[float, str, float]:
    vibration = config.vibration
    temperature = config.temperature
    if sensor_type == "vibration":
        baseline, warning, critical, emphasis = (
            vibration.baseline,
            vibration.warning,
            vibration.critical,
            1.15 if plan.trajectory == "abnormal_vibration" else 1.0,
        )
    else:
        baseline, warning, critical, emphasis = (
            temperature.baseline,
            temperature.warning,
            temperature.critical,
            1.12 if plan.trajectory == "overheating" else 1.0,
        )

    if plan.drift_sensor == sensor_type:
        baseline += day_offset * 0.35

    spread = rng.uniform(-0.8, 1.2)
    measurement = baseline + health * (critical - baseline) * 0.55 * emphasis + spread
    if plan.intermittent and rng.random() < config.intermittent_spike_probability:
        measurement += (critical - baseline) * 0.35
    if failed_today:
        measurement = critical + rng.uniform(0.1, 0.6)
    if in_recovery:
        measurement = baseline + rng.uniform(-0.5, 1.0)

    measurement = round(max(0.0, measurement), 3)
    if measurement >= critical:
        status = "critical"
    elif measurement >= warning:
        status = "warning"
    else:
        status = "normal"
    degradation = round(min(1.0, measurement / critical), 4)
    return measurement, status, degradation


def _build_reliability_observations(
    config: FaultSimulationConfig,
    plans: list[MachinePlan],
    failures: dict[str, JsonRecord],
    maintenance: list[JsonRecord],
    runtime: dict[str, float],
) -> list[JsonRecord]:
    records: list[JsonRecord] = []
    observation_start = _timestamp(config.start_date, 0)
    observation_end = _timestamp(config.end_date, 23)
    prediction_time = observation_start

    for index, plan in enumerate(sorted(plans, key=lambda item: item.machine_id), start=1):
        failure = failures.get(plan.machine_id)
        failed = failure is not None
        event_time = failure["failed_at"] if failure else ""
        ttf = _hours_between(prediction_time, event_time) if failed else None
        maint_count = sum(1 for row in maintenance if row["machine_id"] == plan.machine_id)
        records.append(
            {
                "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
                "observation_id": f"REL-{index:06d}",
                "machine_id": plan.machine_id,
                "observation_start": observation_start,
                "observation_end": observation_end,
                "prediction_time": prediction_time,
                "event_time": event_time,
                "failed_during_window": failed,
                "time_to_failure_hours": round(ttf, 2) if ttf is not None else "",
                "operational_exposure_hours": round(runtime.get(plan.machine_id, 0.0), 2),
                "right_censored": not failed,
                "failure_id": failure["failure_id"] if failure else "",
                "maintenance_count": maint_count,
            }
        )
    return records


def _build_label_row(
    config: FaultSimulationConfig,
    plan: MachinePlan,
    telemetry: JsonRecord,
    failed_today: bool,
    failure: JsonRecord | None,
    fault_onset: str | None,
    category: str,
    in_recovery: bool,
) -> JsonRecord:
    observation_time = str(telemetry["timestamp"])
    prediction_time = observation_time
    observation_window_end = _timestamp(config.end_date, 23)
    temporal = derive_point_label_temporal_semantics(
        observation_time=observation_time,
        prediction_time=prediction_time,
        observation_window_end=observation_window_end,
        failure_in_window=failure is not None,
        event_time=str(failure["failed_at"]) if failure else "",
    )
    is_anomalous = category not in {"normal_operation", "post_maintenance_recovery"} and (
        fault_onset is None or observation_time >= fault_onset
    )
    if in_recovery:
        category_label = "post_maintenance_recovery"
        is_anomalous = False
    else:
        category_label = category
    return {
        "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
        "label_id": f"LBL-{telemetry['sensor_event_id']}",
        "sensor_event_id": telemetry["sensor_event_id"],
        "machine_id": plan.machine_id,
        "observation_time": observation_time,
        "prediction_time": prediction_time,
        "event_time": temporal.event_time,
        "label_available_time": temporal.label_available_time,
        "is_anomalous": is_anomalous,
        "fault_category": category_label,
        "fault_severity": _severity_from_status(str(telemetry["threshold_status"])),
        "failure_observed_by_prediction_time": temporal.failure_observed_by_prediction_time,
        "remaining_useful_life_hours": round(temporal.remaining_useful_life_hours, 2)
        if temporal.remaining_useful_life_hours is not None
        else "",
        "time_to_failure_hours": round(temporal.time_to_failure_hours, 2)
        if temporal.time_to_failure_hours is not None
        else "",
        "right_censored": temporal.right_censored,
        "maintenance_intervention": plan.trajectory == "preventive_maintenance"
        or temporal.failure_observed_by_prediction_time,
        "recovery_indicator": in_recovery,
    }


def _summarise_run(
    config: FaultSimulationConfig,
    plans: list[MachinePlan],
    telemetry: list[JsonRecord],
    faults: list[JsonRecord],
    failures: list[JsonRecord],
    maintenance: list[JsonRecord],
    reliability: list[JsonRecord],
    labels: list[JsonRecord],
) -> dict[str, Any]:
    asset_count = len(plans)
    machine_ids = frozenset(plan.machine_id for plan in plans)
    dispositions = compute_asset_dispositions(machine_ids, faults, failures, reliability)
    reconcile_disposition_counts(asset_count, dispositions)
    category_counts: dict[str, int] = {}
    for row in faults:
        key = str(row["fault_category"])
        category_counts[key] = category_counts.get(key, 0) + 1
    missing_measurements = sum(
        1 for row in telemetry if row["measurement"] == "" or row["measurement"] is None
    )
    return {
        "asset_count": asset_count,
        "telemetry_record_count": len(telemetry),
        "fault_count": len(faults),
        "failure_count": len(failures),
        "maintenance_event_count": len(maintenance),
        **dispositions,
        "fault_category_distribution": category_counts,
        "missing_value_count": missing_measurements,
        "label_count": len(labels),
        "generation_mode": config.generation_mode,
        "random_seed": config.random_seed,
        "trajectory_assignments": {
            plan.machine_id: plan.trajectory
            for plan in sorted(plans, key=lambda item: item.machine_id)
        },
    }


def _append_preventive_maintenance(
    maintenance: list[JsonRecord],
    counter: int,
    plan: MachinePlan,
    config: FaultSimulationConfig,
    day_offset: int,
) -> None:
    start = _timestamp(config.start_date + timedelta(days=day_offset), 6)
    complete = _timestamp(config.start_date + timedelta(days=day_offset), 10)
    maintenance.append(
        {
            "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
            "maintenance_event_id": f"MNT-{counter:06d}",
            "machine_id": plan.machine_id,
            "event_type": "preventive",
            "started_at": start,
            "completed_at": complete,
            "work_order_id": f"WO-PREV-{plan.machine_id}-{day_offset}",
            "outcome": "completed",
            "downtime_minutes": 240,
            "related_failure_id": "",
        }
    )


def _append_corrective_maintenance(
    maintenance: list[JsonRecord],
    counter: int,
    plan: MachinePlan,
    config: FaultSimulationConfig,
    timestamp: str,
    failure_id: str,
    downtime: int,
) -> None:
    start_dt = _parse_ts(timestamp)
    complete_dt = start_dt + timedelta(minutes=downtime)
    maintenance.append(
        {
            "contract_version": INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
            "maintenance_event_id": f"MNT-{counter:06d}",
            "machine_id": plan.machine_id,
            "event_type": "corrective",
            "started_at": timestamp,
            "completed_at": _format_ts(complete_dt),
            "work_order_id": f"WO-CORR-{failure_id}",
            "outcome": "completed",
            "downtime_minutes": downtime,
            "related_failure_id": failure_id,
        }
    )


def _in_post_maintenance_recovery(
    plan: MachinePlan,
    config: FaultSimulationConfig,
    day_offset: int,
    maintenance: list[JsonRecord],
) -> bool:
    if plan.trajectory != "preventive_maintenance":
        return False
    for row in maintenance:
        if row["machine_id"] != plan.machine_id:
            continue
        start_day = _parse_ts(str(row["started_at"])).date()
        base = config.start_date
        start_offset = (start_day - base).days
        if start_offset <= day_offset <= start_offset + 1:
            return True
    return False


def _fault_category_for_plan(plan: MachinePlan) -> str:
    mapping = {
        "gradual_degradation": "gradual_degradation",
        "abrupt_failure": "abrupt_fault",
        "overheating": "overheating",
        "abnormal_vibration": "abnormal_vibration",
        "sensor_drift": "sensor_drift",
        "intermittent_fault": "intermittent_fault",
    }
    return mapping.get(plan.trajectory, "gradual_degradation")


def _fault_class(category: str) -> str:
    if category == "sensor_drift":
        return "sensor_fault"
    if category in {"overheating", "abnormal_vibration", "gradual_degradation"}:
        return "process_deviation"
    return "process_deviation"


def _primary_sensor(plan: MachinePlan) -> str:
    if plan.trajectory == "overheating":
        return "temperature"
    if plan.trajectory == "abnormal_vibration":
        return "vibration"
    return plan.drift_sensor or "vibration"


def _failure_mode(trajectory: str) -> str:
    modes = {
        "gradual_degradation": "wear_out",
        "abrupt_failure": "sudden_breakdown",
        "overheating": "thermal_overload",
        "abnormal_vibration": "bearing_failure",
        "sensor_drift": "degraded_component",
        "intermittent_fault": "intermittent_fault_escalation",
    }
    return modes.get(trajectory, "unspecified")


def _severity(health: float) -> str:
    if health >= 0.85:
        return "critical"
    if health >= 0.6:
        return "major"
    return "minor"


def _severity_from_status(status: str) -> str:
    if status == "critical":
        return "critical"
    if status == "warning":
        return "major"
    return "minor"


def _maintenance_state(status: str, failed: bool) -> str:
    if failed:
        return "required"
    if status == "critical":
        return "required"
    if status == "warning":
        return "scheduled"
    return "none"


def _timestamp(day: date, hour: int) -> str:
    return datetime(day.year, day.month, day.day, hour, 0, 0, tzinfo=UTC).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )


def _parse_ts(value: str) -> datetime:
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    return datetime.fromisoformat(value).astimezone(UTC)


def _format_ts(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _hours_between(start: str, end: str) -> float | None:
    if not start or not end:
        return None
    delta = _parse_ts(end) - _parse_ts(start)
    return delta.total_seconds() / 3600.0


def _build_run_id(config: FaultSimulationConfig) -> str:
    payload = (
        f"{config.profile_version}|{config.schema_version}|{config.random_seed}|"
        f"{config.start_date.isoformat()}|{config.end_date.isoformat()}|{config.generation_mode}"
    )
    return f"fault-{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:16]}"

"""Dataset contracts for M04 fault-simulation outputs (isolated under `.generated/`)."""

from __future__ import annotations

from dataclasses import dataclass

FAULT_DATASET_SCHEMA_VERSION = "1.0.0"
FAULT_SYNTHETIC_CLASSIFICATION = "synthetic_fault_scenario_sample"

METADATA_FILENAMES = (
    "fault_schema_metadata.json",
    "fault_generation_manifest.json",
    "fault_lineage.json",
    "fault_generation_summary.md",
)


@dataclass(frozen=True)
class FaultDatasetSchema:
    """Schema metadata for one fault-simulation dataset file."""

    dataset_name: str
    schema_version: str
    filename: str
    file_format: str
    primary_key: tuple[str, ...]
    fields: tuple[str, ...]
    timestamp_fields: tuple[str, ...] = ()
    logical_owner: str = "reliability"


FAULT_SCHEMAS: dict[str, FaultDatasetSchema] = {
    "instrumented_equipment_health": FaultDatasetSchema(
        dataset_name="instrumented_equipment_health",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="instrumented_equipment_health.jsonl",
        file_format="jsonl",
        primary_key=("sensor_event_id",),
        fields=(
            "sensor_event_id",
            "timestamp",
            "plant_id",
            "line_id",
            "machine_id",
            "sensor_id",
            "sensor_type",
            "measurement",
            "measurement_unit",
            "warning_threshold",
            "critical_threshold",
            "threshold_status",
            "runtime_hours",
            "service_hours_since_maintenance",
            "degradation_index",
            "operating_mode",
            "maintenance_state",
        ),
        timestamp_fields=("timestamp",),
        logical_owner="telemetry",
    ),
    "fault_observations": FaultDatasetSchema(
        dataset_name="fault_observations",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="fault_observations.jsonl",
        file_format="jsonl",
        primary_key=("fault_id",),
        fields=(
            "contract_version",
            "fault_id",
            "observed_at",
            "machine_id",
            "sensor_id",
            "fault_class",
            "fault_category",
            "severity",
            "description",
            "confidence",
            "onset_at",
        ),
        timestamp_fields=("observed_at", "onset_at"),
    ),
    "failure_events": FaultDatasetSchema(
        dataset_name="failure_events",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="failure_events.jsonl",
        file_format="jsonl",
        primary_key=("failure_id",),
        fields=(
            "contract_version",
            "failure_id",
            "failed_at",
            "machine_id",
            "component_id",
            "failure_mode",
            "severity",
            "downtime_minutes",
            "fault_id",
        ),
        timestamp_fields=("failed_at",),
    ),
    "maintenance_events": FaultDatasetSchema(
        dataset_name="maintenance_events",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="maintenance_events.jsonl",
        file_format="jsonl",
        primary_key=("maintenance_event_id",),
        fields=(
            "contract_version",
            "maintenance_event_id",
            "machine_id",
            "event_type",
            "started_at",
            "completed_at",
            "work_order_id",
            "outcome",
            "downtime_minutes",
            "related_failure_id",
        ),
        timestamp_fields=("started_at", "completed_at"),
    ),
    "reliability_observations": FaultDatasetSchema(
        dataset_name="reliability_observations",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="reliability_observations.jsonl",
        file_format="jsonl",
        primary_key=("observation_id",),
        fields=(
            "contract_version",
            "observation_id",
            "machine_id",
            "observation_start",
            "observation_end",
            "prediction_time",
            "event_time",
            "failed_during_window",
            "time_to_failure_hours",
            "operational_exposure_hours",
            "right_censored",
            "failure_id",
            "maintenance_count",
        ),
        timestamp_fields=("observation_start", "observation_end", "prediction_time", "event_time"),
    ),
    "ground_truth_labels": FaultDatasetSchema(
        dataset_name="ground_truth_labels",
        schema_version=FAULT_DATASET_SCHEMA_VERSION,
        filename="ground_truth_labels.jsonl",
        file_format="jsonl",
        primary_key=("label_id",),
        fields=(
            "contract_version",
            "label_id",
            "sensor_event_id",
            "machine_id",
            "observation_time",
            "prediction_time",
            "event_time",
            "label_available_time",
            "is_anomalous",
            "fault_category",
            "fault_severity",
            "failure_observed_by_prediction_time",
            "remaining_useful_life_hours",
            "time_to_failure_hours",
            "right_censored",
            "maintenance_intervention",
            "recovery_indicator",
        ),
        timestamp_fields=(
            "observation_time",
            "prediction_time",
            "event_time",
            "label_available_time",
        ),
    ),
}


SAFE_FAULT_GENERATION_MODES = frozenset(
    {
        "fault_ci_smoke",
        "fault_local_extended",
        "fault_scenario_acceptance",
    }
)

FAULT_CATEGORIES: tuple[str, ...] = (
    "normal_operation",
    "gradual_degradation",
    "abrupt_fault",
    "overheating",
    "abnormal_vibration",
    "sensor_drift",
    "intermittent_fault",
    "equipment_failure",
    "preventive_maintenance",
    "corrective_maintenance",
    "post_maintenance_recovery",
)

TRAJECTORY_KEYS: tuple[str, ...] = (
    "normal_censored",
    "gradual_degradation",
    "abrupt_failure",
    "overheating",
    "abnormal_vibration",
    "sensor_drift",
    "intermittent_fault",
    "preventive_maintenance",
)

"""Typed views of industrial entities materialised in portfolio raw datasets."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from manufacturing_intelligence.domain.identifiers import (
    machine_belongs_to_line,
    validate_machine_id,
    validate_plant_id,
)
from manufacturing_intelligence.domain.measurements import (
    canonical_unit,
    expected_sensor_unit,
    measurement_in_range,
)


@dataclass(frozen=True)
class ContractIssue:
    """Single domain-contract violation (distinct from ingestion ValidationIssue)."""

    entity: str
    field: str
    code: str
    message: str


@dataclass(frozen=True)
class TelemetryReading:
    """Industrial telemetry / sensor measurement (equipment_health grain)."""

    sensor_event_id: str
    event_timestamp: str
    plant_id: str
    line_id: str
    machine_id: str
    sensor_id: str
    sensor_type: str
    measurement: float
    measurement_unit: str
    warning_threshold: float
    critical_threshold: float
    threshold_status: str
    runtime_hours: float
    service_hours_since_maintenance: float
    degradation_index: float
    operating_mode: str
    maintenance_state: str

    @classmethod
    def from_mapping(
        cls, record: Mapping[str, Any]
    ) -> tuple[TelemetryReading | None, list[ContractIssue]]:
        issues: list[ContractIssue] = []
        try:
            measurement = float(record["measurement"])
        except (KeyError, TypeError, ValueError):
            issues.append(
                _issue("TelemetryReading", "measurement", "INVALID_TYPE", "measurement required")
            )
            return None, issues
        entity = cls(
            sensor_event_id=str(record["sensor_event_id"]),
            event_timestamp=str(record["timestamp"]),
            plant_id=str(record["plant_id"]),
            line_id=str(record["line_id"]),
            machine_id=str(record["machine_id"]),
            sensor_id=str(record["sensor_id"]),
            sensor_type=str(record["sensor_type"]),
            measurement=measurement,
            measurement_unit=str(record["measurement_unit"]),
            warning_threshold=float(record["warning_threshold"]),
            critical_threshold=float(record["critical_threshold"]),
            threshold_status=str(record["threshold_status"]),
            runtime_hours=float(record["runtime_hours"]),
            service_hours_since_maintenance=float(record["service_hours_since_maintenance"]),
            degradation_index=float(record["degradation_index"]),
            operating_mode=str(record["operating_mode"]),
            maintenance_state=str(record["maintenance_state"]),
        )
        issues.extend(entity.validate())
        return entity, issues

    def validate(self) -> list[ContractIssue]:
        issues: list[ContractIssue] = []
        if not validate_plant_id(self.plant_id):
            issues.append(
                _issue("TelemetryReading", "plant_id", "INVALID_REFERENCE", "plant_id format")
            )
        if not validate_machine_id(self.machine_id):
            issues.append(
                _issue("TelemetryReading", "machine_id", "INVALID_REFERENCE", "machine_id format")
            )
        if not machine_belongs_to_line(self.machine_id, self.line_id, self.plant_id):
            issues.append(
                _issue(
                    "TelemetryReading",
                    "machine_id",
                    "INVALID_REFERENCE",
                    "machine/plant/line hierarchy incoherent",
                )
            )
        expected_unit = expected_sensor_unit(self.sensor_type)
        if expected_unit is None:
            issues.append(
                _issue(
                    "TelemetryReading",
                    "sensor_type",
                    "INVALID_CATEGORY",
                    "unsupported portfolio sensor type",
                )
            )
        elif canonical_unit(self.measurement_unit) != expected_unit:
            issues.append(
                _issue(
                    "TelemetryReading",
                    "measurement_unit",
                    "INVALID_UNIT",
                    "unit does not match sensor type",
                )
            )
        if not measurement_in_range(self.sensor_type, self.measurement):
            issues.append(
                _issue(
                    "TelemetryReading",
                    "measurement",
                    "OUT_OF_RANGE",
                    "measurement outside portfolio bounds",
                )
            )
        if self.warning_threshold >= self.critical_threshold:
            issues.append(
                _issue(
                    "TelemetryReading",
                    "warning_threshold",
                    "OUT_OF_RANGE",
                    "warning must be below critical",
                )
            )
        if self.runtime_hours < 0 or self.service_hours_since_maintenance < 0:
            issues.append(
                _issue("TelemetryReading", "runtime_hours", "OUT_OF_RANGE", "negative runtime")
            )
        return issues


@dataclass(frozen=True)
class ProductionEvent:
    """Production run event (production_events grain)."""

    event_id: str
    event_timestamp: str
    plant_id: str
    production_line_id: str
    machine_id: str
    product_id: str
    production_order_id: str
    batch_id: str
    shift_id: str
    planned_quantity: int
    produced_quantity: int
    accepted_quantity: int
    rejected_quantity: int
    cycle_time_seconds: float
    target_cycle_time_seconds: int
    downtime_duration_minutes: int
    event_type: str
    operating_status: str

    @classmethod
    def from_mapping(
        cls, record: Mapping[str, Any]
    ) -> tuple[ProductionEvent | None, list[ContractIssue]]:
        issues: list[ContractIssue] = []
        try:
            entity = cls(
                event_id=str(record["event_id"]),
                event_timestamp=str(record["event_timestamp"]),
                plant_id=str(record["plant_id"]),
                production_line_id=str(record["production_line_id"]),
                machine_id=str(record["machine_id"]),
                product_id=str(record["product_id"]),
                production_order_id=str(record["production_order_id"]),
                batch_id=str(record["batch_id"]),
                shift_id=str(record["shift_id"]),
                planned_quantity=int(record["planned_quantity"]),
                produced_quantity=int(record["produced_quantity"]),
                accepted_quantity=int(record["accepted_quantity"]),
                rejected_quantity=int(record["rejected_quantity"]),
                cycle_time_seconds=float(record["cycle_time_seconds"]),
                target_cycle_time_seconds=int(record["target_cycle_time_seconds"]),
                downtime_duration_minutes=int(record["downtime_duration_minutes"]),
                event_type=str(record["event_type"]),
                operating_status=str(record["operating_status"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            issues.append(
                _issue(
                    "ProductionEvent",
                    "record",
                    "MISSING_FIELD",
                    f"incomplete production record: {exc}",
                )
            )
            return None, issues
        issues.extend(entity.validate())
        return entity, issues

    def validate(self) -> list[ContractIssue]:
        issues: list[ContractIssue] = []
        if self.accepted_quantity + self.rejected_quantity != self.produced_quantity:
            issues.append(
                _issue(
                    "ProductionEvent",
                    "accepted_quantity",
                    "INVALID_QUANTITY_RELATIONSHIP",
                    "accepted + rejected must equal produced",
                )
            )
        if not machine_belongs_to_line(self.machine_id, self.production_line_id, self.plant_id):
            issues.append(
                _issue(
                    "ProductionEvent",
                    "production_line_id",
                    "INVALID_REFERENCE",
                    "line/plant/machine hierarchy incoherent",
                )
            )
        if self.downtime_duration_minutes < 0 or self.produced_quantity < 0:
            issues.append(
                _issue("ProductionEvent", "produced_quantity", "OUT_OF_RANGE", "negative quantity")
            )
        return issues


@dataclass(frozen=True)
class QualityObservation:
    """Quality inspection observation (quality_checks grain)."""

    inspection_id: str
    inspection_timestamp: str
    plant_id: str
    line_id: str
    machine_id: str
    batch_id: str
    product_id: str
    quality_metric: str
    sample_size: int
    defective_units: int
    measured_value: float
    lower_specification_limit: float
    upper_specification_limit: float
    inspection_result: str
    defect_category: str
    severity: str

    @classmethod
    def from_mapping(
        cls, record: Mapping[str, Any]
    ) -> tuple[QualityObservation | None, list[ContractIssue]]:
        issues: list[ContractIssue] = []
        defect_category = record.get("defect_category")
        if defect_category is None:
            defect_category = ""
        try:
            entity = cls(
                inspection_id=str(record["inspection_id"]),
                inspection_timestamp=str(record["inspection_timestamp"]),
                plant_id=str(record["plant_id"]),
                line_id=str(record["line_id"]),
                machine_id=str(record["machine_id"]),
                batch_id=str(record["batch_id"]),
                product_id=str(record["product_id"]),
                quality_metric=str(record["quality_metric"]),
                sample_size=int(record["sample_size"]),
                defective_units=int(record["defective_units"]),
                measured_value=float(record["measured_value"]),
                lower_specification_limit=float(record["lower_specification_limit"]),
                upper_specification_limit=float(record["upper_specification_limit"]),
                inspection_result=str(record["inspection_result"]),
                defect_category=str(defect_category),
                severity=str(record["severity"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            issues.append(
                _issue(
                    "QualityObservation",
                    "record",
                    "MISSING_FIELD",
                    f"incomplete quality record: {exc}",
                )
            )
            return None, issues
        issues.extend(entity.validate())
        return entity, issues

    def validate(self) -> list[ContractIssue]:
        issues: list[ContractIssue] = []
        if self.lower_specification_limit > self.upper_specification_limit:
            issues.append(
                _issue(
                    "QualityObservation",
                    "lower_specification_limit",
                    "OUT_OF_RANGE",
                    "LSL exceeds USL",
                )
            )
        if self.defective_units < 0 or self.defective_units > self.sample_size:
            issues.append(
                _issue(
                    "QualityObservation",
                    "defective_units",
                    "INVALID_QUANTITY_RELATIONSHIP",
                    "defective_units incoherent",
                )
            )
        within_limits = (
            self.lower_specification_limit <= self.measured_value <= self.upper_specification_limit
        )
        expected = "pass" if within_limits else "fail"
        if self.inspection_result != expected:
            issues.append(
                _issue(
                    "QualityObservation",
                    "inspection_result",
                    "INVALID_DERIVED_FIELD",
                    "inspection_result inconsistent with limits",
                )
            )
        return issues


def _issue(entity: str, field: str, code: str, message: str) -> ContractIssue:
    return ContractIssue(entity=entity, field=field, code=code, message=message)


def parse_timestamp_utc(value: str) -> datetime | None:
    """Parse portfolio timestamp strings for boundary tests."""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None

"""Logical industrial entities reserved for UPGRADE-M04 (not yet in tracked raw data)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from manufacturing_intelligence.domain.conventions import INDUSTRIAL_DOMAIN_CONTRACT_VERSION

OperatingStateCode = Literal[
    "running",
    "idle",
    "changeover",
    "degraded",
    "stopped",
    "maintenance",
    "unknown",
]

FaultClass = Literal["sensor_fault", "process_deviation", "operator_alert", "unknown"]
FailureSeverity = Literal["minor", "major", "critical"]
MaintenanceEventType = Literal["inspection", "preventive", "corrective", "replacement"]


@dataclass(frozen=True)
class OperatingState:
    """Machine operating state snapshot (extends portfolio production operating_status)."""

    contract_version: str
    machine_id: str
    effective_timestamp: str
    state: OperatingStateCode
    production_line_id: str
    plant_id: str

    def __post_init__(self) -> None:
        if self.contract_version != INDUSTRIAL_DOMAIN_CONTRACT_VERSION:
            raise ValueError("unsupported operating state contract version")


@dataclass(frozen=True)
class FaultObservation:
    """Detected fault signal prior to confirmed failure (M04 fault injection target)."""

    contract_version: str
    fault_id: str
    observed_at: str
    machine_id: str
    sensor_id: str | None
    fault_class: FaultClass
    description: str
    confidence: float

    def __post_init__(self) -> None:
        if self.contract_version != INDUSTRIAL_DOMAIN_CONTRACT_VERSION:
            raise ValueError("unsupported fault contract version")
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence must be between 0 and 1")


@dataclass(frozen=True)
class FailureEvent:
    """Confirmed equipment or component failure."""

    contract_version: str
    failure_id: str
    failed_at: str
    machine_id: str
    component_id: str | None
    failure_mode: str
    severity: FailureSeverity
    downtime_minutes: int

    def __post_init__(self) -> None:
        if self.contract_version != INDUSTRIAL_DOMAIN_CONTRACT_VERSION:
            raise ValueError("unsupported failure contract version")
        if self.downtime_minutes < 0:
            raise ValueError("downtime_minutes must be non-negative")


@dataclass(frozen=True)
class MaintenanceEvent:
    """Maintenance work execution record (CMMS-style logical entity)."""

    contract_version: str
    maintenance_event_id: str
    machine_id: str
    event_type: MaintenanceEventType
    started_at: str
    completed_at: str | None
    work_order_id: str
    outcome: str

    def __post_init__(self) -> None:
        if self.contract_version != INDUSTRIAL_DOMAIN_CONTRACT_VERSION:
            raise ValueError("unsupported maintenance contract version")

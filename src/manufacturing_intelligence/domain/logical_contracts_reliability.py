"""Reliability and label contracts introduced in UPGRADE-M04."""

from __future__ import annotations

from dataclasses import dataclass

from manufacturing_intelligence.domain.conventions import INDUSTRIAL_DOMAIN_CONTRACT_VERSION


@dataclass(frozen=True)
class ReliabilityObservation:
    """Asset-level observation window for survival and failure-rate analysis."""

    contract_version: str
    observation_id: str
    machine_id: str
    observation_start: str
    observation_end: str
    prediction_time: str
    failed_during_window: bool
    right_censored: bool
    operational_exposure_hours: float
    event_time: str | None = None
    time_to_failure_hours: float | None = None
    failure_id: str | None = None
    maintenance_count: int = 0

    def __post_init__(self) -> None:
        if self.contract_version != INDUSTRIAL_DOMAIN_CONTRACT_VERSION:
            raise ValueError("unsupported reliability contract version")
        if self.operational_exposure_hours < 0:
            raise ValueError("operational_exposure_hours must be non-negative")
        if self.failed_during_window == self.right_censored:
            raise ValueError("exactly one of failed_during_window or right_censored must be true")
        if self.maintenance_count < 0:
            raise ValueError("maintenance_count must be non-negative")

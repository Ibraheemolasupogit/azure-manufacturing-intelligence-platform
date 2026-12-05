"""Deterministic industrial fault and failure scenario generation (UPGRADE-M04)."""

from manufacturing_intelligence.data_generation.fault_simulation.engine import (
    FaultGenerationResult,
    generate_fault_scenarios,
    validate_fault_generation_run,
)

__all__ = [
    "FaultGenerationResult",
    "generate_fault_scenarios",
    "validate_fault_generation_run",
]

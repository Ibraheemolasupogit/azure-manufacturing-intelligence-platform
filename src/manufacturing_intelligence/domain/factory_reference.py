"""Optional alignment with Microsoft Factory TireForge scenario (mapping only)."""

from __future__ import annotations

from dataclasses import dataclass

from manufacturing_intelligence.domain.measurements import FACTORY_REFERENCE_SENSOR_UNITS


@dataclass(frozen=True)
class FactoryMachineMapping:
    """Maps a Factory lab machine ID to a portfolio synthetic machine ID."""

    factory_machine_id: str
    portfolio_machine_id: str
    notes: str


TIREFORGE_MACHINE_MAPPINGS: tuple[FactoryMachineMapping, ...] = (
    FactoryMachineMapping("MX-001", "MACH-01-01-01", "Mixer — first machine on line 01-01"),
    FactoryMachineMapping("MX-002", "MACH-01-01-02", "Second machine slot on line 01-01"),
    FactoryMachineMapping("MX-003", "MACH-01-02-01", "Line 01-02 representative"),
    FactoryMachineMapping("MX-004", "MACH-01-02-02", "Line 01-02 secondary"),
    FactoryMachineMapping(
        "IS-005",
        "MACH-01-01-01",
        "Inspection station alias for threshold demos",
    ),
)

FACTORY_SENSOR_TYPES = frozenset(FACTORY_REFERENCE_SENSOR_UNITS)


def portfolio_machine_for_factory(factory_machine_id: str) -> str | None:
    for mapping in TIREFORGE_MACHINE_MAPPINGS:
        if mapping.factory_machine_id == factory_machine_id:
            return mapping.portfolio_machine_id
    return None

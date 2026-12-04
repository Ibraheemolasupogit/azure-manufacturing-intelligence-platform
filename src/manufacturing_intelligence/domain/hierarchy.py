"""ISA-95-inspired asset hierarchy built from the synthetic entity catalog."""

from __future__ import annotations

from dataclasses import dataclass

from manufacturing_intelligence.data_generation.catalog import EntityCatalog, Machine
from manufacturing_intelligence.domain.entities import ContractIssue
from manufacturing_intelligence.domain.identifiers import (
    machine_belongs_to_line,
    validate_line_id,
    validate_plant_id,
)


@dataclass(frozen=True)
class ProductionLineNode:
    line_id: str
    plant_id: str
    machines: tuple[Machine, ...]


@dataclass(frozen=True)
class PlantNode:
    plant_id: str
    lines: tuple[ProductionLineNode, ...]


@dataclass(frozen=True)
class AssetHierarchy:
    """Level-3/2 view: plants, lines, and machines (Brief §14)."""

    enterprise_name: str
    plants: tuple[PlantNode, ...]

    def machine_ids(self) -> frozenset[str]:
        return frozenset(
            machine.machine_id
            for plant in self.plants
            for line in plant.lines
            for machine in line.machines
        )

    def line_ids(self) -> frozenset[str]:
        return frozenset(line.line_id for plant in self.plants for line in plant.lines)


def build_asset_hierarchy(
    catalog: EntityCatalog,
    *,
    enterprise_name: str = "Meridian Manufacturing Group",
) -> AssetHierarchy:
    """Materialise hierarchy from the deterministic synthetic catalog."""
    lines_by_plant: dict[str, list[ProductionLineNode]] = {}
    machines_by_line: dict[str, list[Machine]] = {}
    for machine in catalog.machines:
        machines_by_line.setdefault(machine.line_id, []).append(machine)
    for line_id in catalog.lines:
        plant_id = _plant_for_line(line_id)
        raw_machines = machines_by_line.get(line_id, [])
        machines = tuple(sorted(raw_machines, key=lambda item: item.machine_id))
        lines_by_plant.setdefault(plant_id, []).append(
            ProductionLineNode(line_id=line_id, plant_id=plant_id, machines=machines)
        )
    plants = tuple(
        PlantNode(
            plant_id=plant_id,
            lines=tuple(sorted(lines_by_plant[plant_id], key=lambda item: item.line_id)),
        )
        for plant_id in catalog.plants
    )
    return AssetHierarchy(enterprise_name=enterprise_name, plants=plants)


def validate_catalog_hierarchy(catalog: EntityCatalog) -> list[ContractIssue]:
    """Referential integrity checks for catalog entities."""
    issues: list[ContractIssue] = []
    for plant_id in catalog.plants:
        if not validate_plant_id(plant_id):
            issues.append(
                ContractIssue(
                    "EntityCatalog",
                    "plants",
                    "INVALID_REFERENCE",
                    f"invalid plant id {plant_id}",
                )
            )
    for line_id in catalog.lines:
        if not validate_line_id(line_id):
            issues.append(
                ContractIssue(
                    "EntityCatalog",
                    "lines",
                    "INVALID_REFERENCE",
                    f"invalid line id {line_id}",
                )
            )
    for machine in catalog.machines:
        if not machine_belongs_to_line(machine.machine_id, machine.line_id, machine.plant_id):
            issues.append(
                ContractIssue(
                    "EntityCatalog",
                    "machines",
                    "INVALID_REFERENCE",
                    f"machine hierarchy incoherent for {machine.machine_id}",
                )
            )
    hierarchy = build_asset_hierarchy(catalog)
    if len(hierarchy.machine_ids()) != len(catalog.machines):
        issues.append(
            ContractIssue(
                "EntityCatalog",
                "machines",
                "DUPLICATE_PRIMARY_KEY",
                "duplicate machine identifiers in catalog",
            )
        )
    return issues


def _plant_for_line(line_id: str) -> str:
    suffix = line_id.removeprefix("LINE-").split("-", 1)[0]
    return f"PLANT-{suffix}"

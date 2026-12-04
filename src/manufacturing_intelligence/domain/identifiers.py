"""Industrial entity identifier patterns and cross-domain reference keys."""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

PLANT_ID_PATTERN = re.compile(r"^PLANT-\d{2}$")
LINE_ID_PATTERN = re.compile(r"^LINE-\d{2}-\d{2}$")
MACHINE_ID_PATTERN = re.compile(r"^MACH-\d{2}-\d{2}-\d{2}$")
PRODUCT_ID_PATTERN = re.compile(r"^PROD-\d{3}$")
MATERIAL_ID_PATTERN = re.compile(r"^MAT-\d{3}$")
WAREHOUSE_ID_PATTERN = re.compile(r"^WH-\d{2}$")
SUPPLIER_ID_PATTERN = re.compile(r"^SUP-\d{3}$")
SENSOR_EVENT_ID_PATTERN = re.compile(r"^EH-\d{6}$")
PRODUCTION_EVENT_ID_PATTERN = re.compile(r"^PE-\d{6}$")
INSPECTION_ID_PATTERN = re.compile(r"^QC-\d{6}$")


class EntityKind(StrEnum):
    """Logical industrial entity kinds aligned with Brief §14 hierarchy."""

    ENTERPRISE_GROUP = "enterprise_group"
    REGION = "region"
    PLANT = "plant"
    PRODUCTION_AREA = "production_area"
    PRODUCTION_LINE = "production_line"
    MACHINE = "machine"
    COMPONENT = "component"
    SENSOR = "sensor"
    PRODUCT = "product"
    BATCH = "batch"
    SHIFT = "shift"


@dataclass(frozen=True)
class CrossDomainRef:
    """Explicit foreign-key style reference between domain entities."""

    field_name: str
    target_kind: EntityKind
    target_dataset: str | None = None


PORTFOLIO_LINE_ID_FIELDS: dict[str, str] = {
    "production_events": "production_line_id",
    "equipment_health": "line_id",
    "quality_checks": "line_id",
}


def validate_plant_id(value: str) -> bool:
    return bool(PLANT_ID_PATTERN.match(value))


def validate_line_id(value: str) -> bool:
    return bool(LINE_ID_PATTERN.match(value))


def validate_machine_id(value: str) -> bool:
    return bool(MACHINE_ID_PATTERN.match(value))


def line_id_for_plant(plant_id: str, line_index: int) -> str:
    """Derive the canonical line identifier for a plant-local line index."""
    plant_suffix = plant_id.removeprefix("PLANT-")
    return f"LINE-{plant_suffix}-{line_index:02d}"


def machine_belongs_to_line(machine_id: str, line_id: str, plant_id: str) -> bool:
    """Check machine, line, and plant identifiers form a coherent hierarchy."""
    if not (
        validate_machine_id(machine_id)
        and validate_line_id(line_id)
        and validate_plant_id(plant_id)
    ):
        return False
    plant_suffix, line_suffix, _machine_suffix = _machine_parts(machine_id)
    expected_plant = f"PLANT-{plant_suffix}"
    expected_line = f"LINE-{plant_suffix}-{line_suffix}"
    return expected_plant == plant_id and expected_line == line_id


def _machine_parts(machine_id: str) -> tuple[str, str, str]:
    body = machine_id.removeprefix("MACH-")
    plant_suffix, line_suffix, machine_suffix = body.split("-", 2)
    return plant_suffix, line_suffix, machine_suffix

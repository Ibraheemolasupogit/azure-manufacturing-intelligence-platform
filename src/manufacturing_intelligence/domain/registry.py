"""Bindings between raw datasets, domain entities, and schema metadata."""

from __future__ import annotations

from manufacturing_intelligence.data_generation.schemas import SCHEMAS, DatasetSchema
from manufacturing_intelligence.domain.conventions import RAW_DATASET_SCHEMA_VERSION

INDUSTRIAL_CORE_DATASETS = frozenset(
    {
        "production_events",
        "equipment_health",
        "quality_checks",
    }
)

SUPPLY_CHAIN_DATASETS = frozenset(
    {
        "inventory_levels",
        "sales_orders",
        "warehouse_movements",
        "supplier_performance",
    }
)

DATASET_TO_ENTITY: dict[str, str] = {
    "production_events": "ProductionEvent",
    "equipment_health": "TelemetryReading",
    "quality_checks": "QualityObservation",
    "inventory_levels": "InventorySnapshot",
    "sales_orders": "SalesOrder",
    "warehouse_movements": "WarehouseMovement",
    "supplier_performance": "SupplierDelivery",
}

LINE_FIELD_BY_DATASET: dict[str, str] = {
    "production_events": "production_line_id",
    "equipment_health": "line_id",
    "quality_checks": "line_id",
}


def schema_for_dataset(name: str) -> DatasetSchema:
    return SCHEMAS[name]


def assert_raw_schema_compatibility() -> list[str]:
    """Verify registry schema versions remain backward compatible."""
    errors: list[str] = []
    for name, schema in SCHEMAS.items():
        if schema.schema_version != RAW_DATASET_SCHEMA_VERSION:
            errors.append(f"{name}: unexpected schema_version {schema.schema_version}")
        if schema.dataset_name != name:
            errors.append(f"{name}: dataset_name mismatch")
    return errors

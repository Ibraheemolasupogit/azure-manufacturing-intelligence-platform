"""Industrial domain contracts (Brief M02 / UPGRADE-M03)."""

from manufacturing_intelligence.domain.conventions import (
    INDUSTRIAL_DOMAIN_CONTRACT_VERSION,
    RAW_DATASET_SCHEMA_VERSION,
    SUPPORTED_RAW_SCHEMA_VERSIONS,
)
from manufacturing_intelligence.domain.entities import (
    ContractIssue,
    ProductionEvent,
    QualityObservation,
    TelemetryReading,
)
from manufacturing_intelligence.domain.hierarchy import AssetHierarchy, build_asset_hierarchy
from manufacturing_intelligence.domain.measurements import (
    PORTFOLIO_SENSOR_UNITS,
    expected_sensor_unit,
)
from manufacturing_intelligence.domain.registry import INDUSTRIAL_CORE_DATASETS

__all__ = [
    "INDUSTRIAL_CORE_DATASETS",
    "INDUSTRIAL_DOMAIN_CONTRACT_VERSION",
    "PORTFOLIO_SENSOR_UNITS",
    "RAW_DATASET_SCHEMA_VERSION",
    "SUPPORTED_RAW_SCHEMA_VERSIONS",
    "AssetHierarchy",
    "ContractIssue",
    "ProductionEvent",
    "QualityObservation",
    "TelemetryReading",
    "build_asset_hierarchy",
    "expected_sensor_unit",
]

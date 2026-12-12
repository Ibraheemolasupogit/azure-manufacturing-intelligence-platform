"""Industrial analytical study templates."""

from manufacturing_intelligence.industrial_eda.studies.cross_domain import run_cross_domain_study
from manufacturing_intelligence.industrial_eda.studies.equipment_telemetry import (
    run_equipment_telemetry_study,
)
from manufacturing_intelligence.industrial_eda.studies.manufacturing_quality import (
    run_manufacturing_quality_study,
)
from manufacturing_intelligence.industrial_eda.studies.production_performance import (
    run_production_performance_study,
)

__all__ = [
    "run_cross_domain_study",
    "run_equipment_telemetry_study",
    "run_manufacturing_quality_study",
    "run_production_performance_study",
]

"""Pure KPI and OEE component calculations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from manufacturing_intelligence.manufacturing_kpi.definitions import (
    METRIC_STATUS_MEASURED,
    METRIC_STATUS_NULL,
    REASON_IMPOSSIBLE_PERFORMANCE,
    REASON_INVALID_CYCLE_TIME,
    REASON_INVALID_QUANTITY,
    REASON_NEGATIVE_RUNTIME,
    REASON_PARTIAL_COMPONENTS,
    REASON_ZERO_PLANNED_TIME,
    REASON_ZERO_RUNTIME,
)


@dataclass(frozen=True)
class QuantityTotals:
    produced: int
    accepted: int
    rejected: int
    planned: int


@dataclass(frozen=True)
class ComponentRatio:
    value: float | None
    numerator: float | int | None
    denominator: float | int | None
    status: str
    reason_codes: tuple[str, ...]


@dataclass(frozen=True)
class OeeResult:
    availability: ComponentRatio
    performance: ComponentRatio
    quality: ComponentRatio
    oee: float | None
    oee_status: str
    reason_codes: tuple[str, ...]


def sum_quantity_totals(rows: list[QuantityTotals]) -> QuantityTotals:
    return QuantityTotals(
        produced=sum(row.produced for row in rows),
        accepted=sum(row.accepted for row in rows),
        rejected=sum(row.rejected for row in rows),
        planned=sum(row.planned for row in rows),
    )


def validate_quantities(totals: QuantityTotals) -> tuple[str, ...]:
    reasons: list[str] = []
    if totals.produced < 0 or totals.accepted < 0 or totals.rejected < 0:
        reasons.append(REASON_INVALID_QUANTITY)
    if totals.accepted + totals.rejected != totals.produced:
        reasons.append(REASON_INVALID_QUANTITY)
    return tuple(reasons)


def compute_availability(
    run_time_seconds: float, planned_production_seconds: float
) -> ComponentRatio:
    if planned_production_seconds <= 0:
        return ComponentRatio(
            None,
            run_time_seconds,
            planned_production_seconds,
            METRIC_STATUS_NULL,
            (REASON_ZERO_PLANNED_TIME,),
        )
    if run_time_seconds < 0:
        return ComponentRatio(
            None,
            run_time_seconds,
            planned_production_seconds,
            METRIC_STATUS_NULL,
            (REASON_NEGATIVE_RUNTIME,),
        )
    value = run_time_seconds / planned_production_seconds
    if value > 1.0:
        return ComponentRatio(
            None,
            run_time_seconds,
            planned_production_seconds,
            METRIC_STATUS_NULL,
            (REASON_NEGATIVE_RUNTIME,),
        )
    return ComponentRatio(
        value, run_time_seconds, planned_production_seconds, METRIC_STATUS_MEASURED, ()
    )


def compute_performance(
    ideal_cycle_seconds: float,
    total_units: int,
    run_time_seconds: float,
) -> ComponentRatio:
    if ideal_cycle_seconds <= 0:
        return ComponentRatio(
            None, None, run_time_seconds, METRIC_STATUS_NULL, (REASON_INVALID_CYCLE_TIME,)
        )
    if run_time_seconds <= 0:
        return ComponentRatio(
            None,
            ideal_cycle_seconds * total_units,
            run_time_seconds,
            METRIC_STATUS_NULL,
            (REASON_ZERO_RUNTIME,),
        )
    numerator = ideal_cycle_seconds * total_units
    value = numerator / run_time_seconds
    if value > 1.0:
        return ComponentRatio(
            None,
            numerator,
            run_time_seconds,
            METRIC_STATUS_NULL,
            (REASON_IMPOSSIBLE_PERFORMANCE,),
        )
    return ComponentRatio(value, numerator, run_time_seconds, METRIC_STATUS_MEASURED, ())


def compute_quality(good_units: int, total_units: int) -> ComponentRatio:
    if total_units < 0 or good_units < 0:
        return ComponentRatio(
            None, good_units, total_units, METRIC_STATUS_NULL, (REASON_INVALID_QUANTITY,)
        )
    if total_units == 0:
        return ComponentRatio(
            None, good_units, total_units, METRIC_STATUS_NULL, (REASON_ZERO_RUNTIME,)
        )
    if good_units > total_units:
        return ComponentRatio(
            None, good_units, total_units, METRIC_STATUS_NULL, (REASON_INVALID_QUANTITY,)
        )
    return ComponentRatio(
        good_units / total_units, good_units, total_units, METRIC_STATUS_MEASURED, ()
    )


def compose_oee(
    availability: ComponentRatio,
    performance: ComponentRatio,
    quality: ComponentRatio,
) -> OeeResult:
    reasons = tuple(
        sorted(set(availability.reason_codes + performance.reason_codes + quality.reason_codes))
    )
    if (
        availability.status == METRIC_STATUS_MEASURED
        and performance.status == METRIC_STATUS_MEASURED
        and quality.status == METRIC_STATUS_MEASURED
        and availability.value is not None
        and performance.value is not None
        and quality.value is not None
    ):
        oee_value = availability.value * performance.value * quality.value
        return OeeResult(
            availability=availability,
            performance=performance,
            quality=quality,
            oee=oee_value,
            oee_status=METRIC_STATUS_MEASURED,
            reason_codes=reasons,
        )
    partial_reasons = reasons + ((REASON_PARTIAL_COMPONENTS,) if not reasons else ())
    return OeeResult(
        availability=availability,
        performance=performance,
        quality=quality,
        oee=None,
        oee_status=METRIC_STATUS_NULL,
        reason_codes=partial_reasons,
    )


def aggregate_ratio_of_sums(components: list[ComponentRatio]) -> ComponentRatio:
    measured = [item for item in components if item.status == METRIC_STATUS_MEASURED]
    if not measured:
        merged_reasons = tuple(sorted({code for item in components for code in item.reason_codes}))
        return ComponentRatio(None, None, None, METRIC_STATUS_NULL, merged_reasons)
    numerator_total = sum(float(item.numerator) for item in measured if item.numerator is not None)
    denominator_total = sum(
        float(item.denominator) for item in measured if item.denominator is not None
    )
    if denominator_total <= 0:
        return ComponentRatio(
            None,
            numerator_total,
            denominator_total,
            METRIC_STATUS_NULL,
            (REASON_ZERO_PLANNED_TIME,),
        )
    value = numerator_total / denominator_total
    if value > 1.0:
        return ComponentRatio(
            None,
            numerator_total,
            denominator_total,
            METRIC_STATUS_NULL,
            (REASON_IMPOSSIBLE_PERFORMANCE,),
        )
    return ComponentRatio(value, numerator_total, denominator_total, METRIC_STATUS_MEASURED, ())


def throughput_per_production_hour(total_units: int, run_time_seconds: float) -> float | None:
    if run_time_seconds <= 0:
        return None
    return total_units / (run_time_seconds / 3600.0)


def component_to_mapping(component: ComponentRatio) -> dict[str, Any]:
    return {
        "value": component.value,
        "numerator": component.numerator,
        "denominator": component.denominator,
        "status": component.status,
        "reason_codes": list(component.reason_codes),
    }

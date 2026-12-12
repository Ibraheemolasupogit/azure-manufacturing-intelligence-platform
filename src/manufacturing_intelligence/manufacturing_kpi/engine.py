"""Machine, line, and plant KPI assembly."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from manufacturing_intelligence.domain.identifiers import machine_belongs_to_line
from manufacturing_intelligence.manufacturing_kpi.calculations import (
    ComponentRatio,
    OeeResult,
    QuantityTotals,
    aggregate_ratio_of_sums,
    component_to_mapping,
    compose_oee,
    compute_availability,
    compute_performance,
    compute_quality,
    sum_quantity_totals,
    throughput_per_production_hour,
    validate_quantities,
)
from manufacturing_intelligence.manufacturing_kpi.definitions import (
    EVIDENCE_OBSERVED,
    EVIDENCE_SYNTHETIC,
    METRIC_STATUS_NULL,
    METRIC_STATUS_PROXY,
    REASON_CROSS_PLANT_CONTAMINATION,
    REASON_HIERARCHY_INCOHERENT,
    REASON_MISSING_TIME_EVIDENCE,
    REASON_MIXED_IDEAL_CYCLE_LINE,
)
from manufacturing_intelligence.manufacturing_kpi.io import GovernedProductionRecord
from manufacturing_intelligence.manufacturing_kpi.time_evidence import (
    ProductionTimeEvidence,
    derive_runtime,
)


@dataclass(frozen=True)
class MachineKpiRecord:
    grain: str
    reporting_window_id: str
    plant_id: str
    production_line_id: str
    machine_id: str
    interval_id: str | None
    quantities: QuantityTotals
    scrap_rejection_proxy: float | None
    good_unit_ratio: float | None
    throughput_units_per_hour: float | None
    planned_production_seconds: float | None
    run_time_seconds: float | None
    downtime_seconds: float | None
    target_variance_units: int | None
    oee: OeeResult
    evidence_class: str
    metric_provenance: dict[str, str]

    def to_mapping(self) -> dict[str, Any]:
        return {
            "grain": self.grain,
            "reporting_window_id": self.reporting_window_id,
            "plant_id": self.plant_id,
            "production_line_id": self.production_line_id,
            "machine_id": self.machine_id,
            "interval_id": self.interval_id,
            "quantities": {
                "produced": self.quantities.produced,
                "accepted": self.quantities.accepted,
                "rejected": self.quantities.rejected,
                "planned": self.quantities.planned,
            },
            "scrap_rejection_proxy": self.scrap_rejection_proxy,
            "good_unit_ratio_label": "accepted_quantity / produced_quantity (not first-pass yield)",
            "good_unit_ratio": self.good_unit_ratio,
            "throughput_units_per_hour": self.throughput_units_per_hour,
            "planned_production_seconds": self.planned_production_seconds,
            "run_time_seconds": self.run_time_seconds,
            "downtime_seconds": self.downtime_seconds,
            "target_variance_units": self.target_variance_units,
            "availability": component_to_mapping(self.oee.availability),
            "performance": component_to_mapping(self.oee.performance),
            "quality": component_to_mapping(self.oee.quality),
            "oee": self.oee.oee,
            "oee_status": self.oee.oee_status,
            "reason_codes": list(self.oee.reason_codes),
            "evidence_class": self.evidence_class,
            "metric_provenance": self.metric_provenance,
        }


def _events_for_interval(
    evidence: ProductionTimeEvidence,
    events_by_id: dict[str, GovernedProductionRecord],
) -> list[GovernedProductionRecord]:
    linked: list[GovernedProductionRecord] = []
    for event_id in evidence.linked_event_ids:
        record = events_by_id.get(event_id)
        if record is not None:
            linked.append(record)
    return linked


def _quantity_row(event: GovernedProductionRecord) -> QuantityTotals:
    item = event.event
    return QuantityTotals(
        produced=item.produced_quantity,
        accepted=item.accepted_quantity,
        rejected=item.rejected_quantity,
        planned=item.planned_quantity,
    )


def compute_machine_kpis(
    events: list[GovernedProductionRecord],
    time_evidence: list[ProductionTimeEvidence],
) -> list[MachineKpiRecord]:
    events_by_id = {record.event.event_id: record for record in events}
    records: list[MachineKpiRecord] = []
    for evidence in sorted(time_evidence, key=lambda item: item.interval_id):
        if not machine_belongs_to_line(
            evidence.machine_id, evidence.production_line_id, evidence.plant_id
        ):
            null_oee = compose_oee(
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_HIERARCHY_INCOHERENT,)
                ),
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_HIERARCHY_INCOHERENT,)
                ),
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_HIERARCHY_INCOHERENT,)
                ),
            )
            records.append(
                MachineKpiRecord(
                    grain="machine",
                    reporting_window_id=evidence.reporting_window_id,
                    plant_id=evidence.plant_id,
                    production_line_id=evidence.production_line_id,
                    machine_id=evidence.machine_id,
                    interval_id=evidence.interval_id,
                    quantities=QuantityTotals(0, 0, 0, 0),
                    scrap_rejection_proxy=None,
                    good_unit_ratio=None,
                    throughput_units_per_hour=None,
                    planned_production_seconds=None,
                    run_time_seconds=None,
                    downtime_seconds=None,
                    target_variance_units=None,
                    oee=null_oee,
                    evidence_class=evidence.evidence_class,
                    metric_provenance={},
                )
            )
            continue
        linked = _events_for_interval(evidence, events_by_id)
        if not linked:
            null_oee = compose_oee(
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_MISSING_TIME_EVIDENCE,)
                ),
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_MISSING_TIME_EVIDENCE,)
                ),
                ComponentRatio(
                    None, None, None, METRIC_STATUS_NULL, (REASON_MISSING_TIME_EVIDENCE,)
                ),
            )
            records.append(
                MachineKpiRecord(
                    grain="machine",
                    reporting_window_id=evidence.reporting_window_id,
                    plant_id=evidence.plant_id,
                    production_line_id=evidence.production_line_id,
                    machine_id=evidence.machine_id,
                    interval_id=evidence.interval_id,
                    quantities=QuantityTotals(0, 0, 0, 0),
                    scrap_rejection_proxy=None,
                    good_unit_ratio=None,
                    throughput_units_per_hour=None,
                    planned_production_seconds=None,
                    run_time_seconds=None,
                    downtime_seconds=None,
                    target_variance_units=None,
                    oee=null_oee,
                    evidence_class=evidence.evidence_class,
                    metric_provenance={},
                )
            )
            continue
        totals = sum_quantity_totals([_quantity_row(item) for item in linked])
        qty_reasons = validate_quantities(totals)
        runtime = derive_runtime(evidence)
        if qty_reasons or runtime.run_time_seconds < 0:
            combined = tuple(sorted(set(qty_reasons + runtime.reason_codes)))
            null_component = ComponentRatio(None, None, None, METRIC_STATUS_NULL, combined)
            oee = compose_oee(null_component, null_component, null_component)
        else:
            availability = compute_availability(
                runtime.run_time_seconds, runtime.planned_production_seconds
            )
            performance = compute_performance(
                evidence.ideal_cycle_time_seconds,
                totals.produced,
                runtime.run_time_seconds,
            )
            quality = compute_quality(totals.accepted, totals.produced)
            oee = compose_oee(availability, performance, quality)
        scrap_proxy = totals.rejected / totals.produced if totals.produced > 0 else None
        good_ratio = totals.accepted / totals.produced if totals.produced > 0 else None
        throughput = throughput_per_production_hour(totals.produced, runtime.run_time_seconds)
        target_variance = totals.produced - totals.planned
        evidence_class = (
            EVIDENCE_SYNTHETIC
            if evidence.evidence_class == "synthetic_assumed"
            else EVIDENCE_OBSERVED
        )
        records.append(
            MachineKpiRecord(
                grain="machine",
                reporting_window_id=evidence.reporting_window_id,
                plant_id=evidence.plant_id,
                production_line_id=evidence.production_line_id,
                machine_id=evidence.machine_id,
                interval_id=evidence.interval_id,
                quantities=totals,
                scrap_rejection_proxy=scrap_proxy,
                good_unit_ratio=good_ratio,
                throughput_units_per_hour=throughput,
                planned_production_seconds=runtime.planned_production_seconds,
                run_time_seconds=runtime.run_time_seconds,
                downtime_seconds=runtime.downtime_seconds,
                target_variance_units=target_variance,
                oee=oee,
                evidence_class=evidence_class,
                metric_provenance={
                    "quantities": "observed_production_events",
                    "time_denominators": evidence.evidence_class,
                    "ideal_cycle_time": evidence.ideal_cycle_time_provenance,
                    "scrap_proxy": "rejected_quantity_ratio",
                },
            )
        )
    return records


def aggregate_line_kpis(machine_records: list[MachineKpiRecord]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str, str], list[MachineKpiRecord]] = {}
    for record in machine_records:
        key = (record.reporting_window_id, record.plant_id, record.production_line_id)
        grouped.setdefault(key, []).append(record)
    results: list[dict[str, Any]] = []
    for (window_id, plant_id, line_id), items in sorted(grouped.items()):
        plant_ids = {item.plant_id for item in items}
        if len(plant_ids) != 1:
            continue
        ideal_cycles = {
            item.metric_provenance.get("ideal_cycle_time", "")
            for item in items
            if item.oee.performance.status != METRIC_STATUS_NULL
        }
        line_reasons: list[str] = []
        if len(ideal_cycles) > 1:
            line_reasons.append(REASON_MIXED_IDEAL_CYCLE_LINE)
        availability = aggregate_ratio_of_sums([item.oee.availability for item in items])
        performance = aggregate_ratio_of_sums([item.oee.performance for item in items])
        quality = aggregate_ratio_of_sums([item.oee.quality for item in items])
        if line_reasons:
            # Ideal cycle time affects performance only; availability stays ratio-of-sums.
            performance = ComponentRatio(
                None,
                performance.numerator,
                performance.denominator,
                METRIC_STATUS_NULL,
                tuple(sorted(set(performance.reason_codes + tuple(line_reasons)))),
            )
        oee = compose_oee(availability, performance, quality)
        totals = sum_quantity_totals([item.quantities for item in items])
        results.append(
            {
                "grain": "production_line",
                "aggregation_method": "ratio_of_sums",
                "reporting_window_id": window_id,
                "plant_id": plant_id,
                "production_line_id": line_id,
                "machine_count": len(items),
                "quantities": {
                    "produced": totals.produced,
                    "accepted": totals.accepted,
                    "rejected": totals.rejected,
                    "planned": totals.planned,
                },
                "availability": component_to_mapping(oee.availability),
                "performance": component_to_mapping(oee.performance),
                "quality": component_to_mapping(oee.quality),
                "oee": oee.oee,
                "oee_status": oee.oee_status,
                "reason_codes": list(oee.reason_codes),
            }
        )
    return results


def aggregate_plant_kpis(machine_records: list[MachineKpiRecord]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, str], list[MachineKpiRecord]] = {}
    for record in machine_records:
        key = (record.reporting_window_id, record.plant_id)
        grouped.setdefault(key, []).append(record)
    results: list[dict[str, Any]] = []
    for (window_id, plant_id), items in sorted(grouped.items()):
        line_ids = {item.production_line_id for item in items}
        if any(item.plant_id != plant_id for item in items):
            continue
        availability = aggregate_ratio_of_sums([item.oee.availability for item in items])
        performance = aggregate_ratio_of_sums([item.oee.performance for item in items])
        quality = aggregate_ratio_of_sums([item.oee.quality for item in items])
        oee = compose_oee(availability, performance, quality)
        totals = sum_quantity_totals([item.quantities for item in items])
        results.append(
            {
                "grain": "plant",
                "aggregation_method": "ratio_of_sums_portfolio",
                "reporting_window_id": window_id,
                "plant_id": plant_id,
                "production_line_ids": sorted(line_ids),
                "machine_count": len(items),
                "quantities": {
                    "produced": totals.produced,
                    "accepted": totals.accepted,
                    "rejected": totals.rejected,
                    "planned": totals.planned,
                },
                "availability": component_to_mapping(oee.availability),
                "performance": component_to_mapping(oee.performance),
                "quality": component_to_mapping(oee.quality),
                "oee": oee.oee,
                "oee_status": oee.oee_status,
                "reason_codes": list(oee.reason_codes),
                "limitation": (
                    "Plant view sums machine run/planned times; not a single physical line runtime."
                ),
            }
        )
        if len({item.plant_id for item in items}) > 1:
            results[-1]["reason_codes"] = sorted(
                set(results[-1]["reason_codes"]) | {REASON_CROSS_PLANT_CONTAMINATION}
            )
    return results


def observe_portfolio_without_time_evidence(
    events: list[GovernedProductionRecord],
    reporting_window_id: str,
) -> list[MachineKpiRecord]:
    """Quantity-only metrics when no interval evidence is available."""
    grouped: dict[tuple[str, str, str], list[GovernedProductionRecord]] = {}
    for record in events:
        event = record.event
        key = (event.plant_id, event.production_line_id, event.machine_id)
        grouped.setdefault(key, []).append(record)
    rows: list[MachineKpiRecord] = []
    null_component = ComponentRatio(
        None, None, None, METRIC_STATUS_NULL, (REASON_MISSING_TIME_EVIDENCE,)
    )
    null_oee = compose_oee(null_component, null_component, null_component)
    for (plant_id, line_id, machine_id), group in sorted(grouped.items()):
        totals = sum_quantity_totals([_quantity_row(item) for item in group])
        scrap_proxy = totals.rejected / totals.produced if totals.produced else None
        good_ratio = totals.accepted / totals.produced if totals.produced else None
        rows.append(
            MachineKpiRecord(
                grain="machine",
                reporting_window_id=reporting_window_id,
                plant_id=plant_id,
                production_line_id=line_id,
                machine_id=machine_id,
                interval_id=None,
                quantities=totals,
                scrap_rejection_proxy=scrap_proxy,
                good_unit_ratio=good_ratio,
                throughput_units_per_hour=None,
                planned_production_seconds=None,
                run_time_seconds=None,
                downtime_seconds=None,
                target_variance_units=totals.produced - totals.planned,
                oee=null_oee,
                evidence_class=EVIDENCE_OBSERVED,
                metric_provenance={
                    "quantities": "observed_production_events",
                    "time_denominators": "unavailable",
                    "scrap_proxy": METRIC_STATUS_PROXY,
                },
            )
        )
    return rows

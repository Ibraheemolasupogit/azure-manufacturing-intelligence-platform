"""Reference mathematical cases for manufacturing KPI calculations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from manufacturing_intelligence.manufacturing_kpi.calculations import (
    OeeResult,
    QuantityTotals,
    aggregate_ratio_of_sums,
    compose_oee,
    compute_availability,
    compute_performance,
    compute_quality,
)
from manufacturing_intelligence.manufacturing_kpi.definitions import (
    METRIC_STATUS_MEASURED,
    METRIC_STATUS_NULL,
    REASON_IMPOSSIBLE_PERFORMANCE,
    REASON_MIXED_IDEAL_CYCLE_LINE,
    REASON_ZERO_RUNTIME,
)
from manufacturing_intelligence.manufacturing_kpi.engine import (
    MachineKpiRecord,
    aggregate_line_kpis,
)
from manufacturing_intelligence.manufacturing_kpi.time_evidence import (
    DowntimeInterval,
    ProductionTimeEvidence,
    derive_runtime,
)


def test_reference_oee_identity() -> None:
    availability = compute_availability(3000.0, 3600.0)
    performance = compute_performance(30.0, 100, 3000.0)
    quality = compute_quality(95, 100)
    result = compose_oee(availability, performance, quality)
    assert result.oee_status == METRIC_STATUS_MEASURED
    assert result.oee == pytest.approx(availability.value * performance.value * quality.value)
    assert result.oee == pytest.approx(0.8333333333 * 1.0 * 0.95)


def test_impossible_performance_is_null_not_clipped() -> None:
    performance = compute_performance(60.0, 100, 3000.0)
    assert performance.status == METRIC_STATUS_NULL
    assert REASON_IMPOSSIBLE_PERFORMANCE in performance.reason_codes


def test_zero_runtime_null_performance() -> None:
    performance = compute_performance(30.0, 10, 0.0)
    assert performance.value is None
    assert REASON_ZERO_RUNTIME in performance.reason_codes


def test_mean_of_ratios_differs_from_ratio_of_sums() -> None:
    machine_a = compute_availability(1000.0, 2000.0)
    machine_b = compute_availability(3000.0, 3000.0)
    unweighted_mean = (machine_a.value + machine_b.value) / 2
    aggregated = aggregate_ratio_of_sums([machine_a, machine_b])
    assert aggregated.value == pytest.approx(4000.0 / 5000.0)
    assert unweighted_mean == pytest.approx(0.75)
    assert aggregated.value != pytest.approx(unweighted_mean)


def test_overlapping_downtime_not_double_counted() -> None:
    start = datetime(2026, 1, 1, 6, 0, tzinfo=UTC)
    end = start + timedelta(hours=1)
    evidence = ProductionTimeEvidence(
        interval_id="PTI-test",
        plant_id="PLANT-01",
        production_line_id="LINE-01-01",
        machine_id="MACH-01-01-01",
        reporting_window_id="w1",
        planned_start_utc=start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        planned_end_utc=end.strftime("%Y-%m-%dT%H:%M:%SZ"),
        planned_exclusion_seconds=0.0,
        ideal_cycle_time_seconds=30.0,
        ideal_cycle_time_provenance="target_cycle_time_from_events",
        downtime_intervals=(
            DowntimeInterval(
                start_utc=start.strftime("%Y-%m-%dT%H:%M:%SZ"),
                end_utc=(start + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
            DowntimeInterval(
                start_utc=(start + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                end_utc=(start + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            ),
        ),
        linked_event_ids=("PE-1",),
        evidence_class="synthetic_assumed",
        assumptions="test",
    )
    runtime = derive_runtime(evidence)
    assert runtime.downtime_seconds == pytest.approx(1800.0)


def test_partial_components_yield_null_oee() -> None:
    availability = compute_availability(1000.0, 2000.0)
    performance = compute_performance(30.0, 10, 0.0)
    quality = compute_quality(8, 10)
    result = compose_oee(availability, performance, quality)
    assert result.oee is None
    assert REASON_ZERO_RUNTIME in result.reason_codes


def _machine_kpi_record_for_line_agg(
    *,
    machine_id: str,
    ideal_cycle_provenance: str,
    oee: OeeResult,
) -> MachineKpiRecord:
    totals = QuantityTotals(produced=10, accepted=9, rejected=1, planned=10)
    return MachineKpiRecord(
        grain="machine",
        reporting_window_id="w1",
        plant_id="PLANT-01",
        production_line_id="LINE-01-01",
        machine_id=machine_id,
        interval_id=f"int-{machine_id}",
        quantities=totals,
        scrap_rejection_proxy=0.1,
        good_unit_ratio=0.9,
        throughput_units_per_hour=36.0,
        planned_production_seconds=2000.0,
        run_time_seconds=1000.0,
        downtime_seconds=0.0,
        target_variance_units=0,
        oee=oee,
        evidence_class="synthetic_assumed",
        metric_provenance={
            "quantities": "observed_production_events",
            "time_denominators": "synthetic_assumed",
            "ideal_cycle_time": ideal_cycle_provenance,
            "scrap_proxy": "rejected_quantity_ratio",
        },
    )


def test_mixed_ideal_cycle_at_line_nulls_performance_not_availability() -> None:
    availability = compute_availability(1000.0, 2000.0)
    performance_a = compute_performance(30.0, 10, 1000.0)
    performance_b = compute_performance(40.0, 10, 1000.0)
    quality = compute_quality(9, 10)
    oee_a = compose_oee(availability, performance_a, quality)
    oee_b = compose_oee(availability, performance_b, quality)
    records = [
        _machine_kpi_record_for_line_agg(
            machine_id="MACH-A",
            ideal_cycle_provenance="cycle_source_a",
            oee=oee_a,
        ),
        _machine_kpi_record_for_line_agg(
            machine_id="MACH-B",
            ideal_cycle_provenance="cycle_source_b",
            oee=oee_b,
        ),
    ]
    line_rows = aggregate_line_kpis(records)
    assert len(line_rows) == 1
    row = line_rows[0]
    assert row["availability"]["status"] == METRIC_STATUS_MEASURED
    assert row["availability"]["value"] == pytest.approx(2000.0 / 4000.0)
    assert row["performance"]["status"] == METRIC_STATUS_NULL
    assert REASON_MIXED_IDEAL_CYCLE_LINE in row["reason_codes"]
    assert row["oee"] is None

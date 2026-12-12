"""Study A — production and operational performance."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_eda.definitions import (
    DISCLAIMER_OBSERVATIONAL,
    DISCLAIMER_SYNTHETIC,
    EVIDENCE_DERIVED_STATISTIC,
    EVIDENCE_HISTORICAL_SYNTHETIC,
)
from manufacturing_intelligence.industrial_eda.descriptive import (
    numeric_summary,
    outlier_diagnostics,
    profile_dataframe,
    summarise_by_groups,
)
from manufacturing_intelligence.industrial_eda.inferential import multiple_testing_summary
from manufacturing_intelligence.industrial_eda.io import (
    load_optional_kpi_summary,
    load_production_dataframe,
)
from manufacturing_intelligence.industrial_eda.sampling_units import (
    compare_two_groups_independent_units,
    count_independent_units_by_group,
    mean_confidence_interval_independent_units,
    suppressed_row_level_comparison,
    unit_inference_metadata,
)
from manufacturing_intelligence.industrial_eda.types import StudyResult


def run_production_performance_study(
    production_events_path: Path,
    *,
    kpi_directory: Path | None,
) -> StudyResult:
    frame, provenance = load_production_dataframe(production_events_path)
    study = StudyResult(
        study_id="study_a_production_performance",
        title="Production and operational performance",
        evidence_class=EVIDENCE_HISTORICAL_SYNTHETIC,
        provenance={"production_events": provenance},
        limitations=[
            {"code": "synthetic_only", "message": DISCLAIMER_SYNTHETIC},
            {"code": "observational", "message": DISCLAIMER_OBSERVATIONAL},
            {
                "code": "repeated_machine_events",
                "message": (
                    "Multiple production events per machine are not independent; "
                    "inferential cycle-time claims use machine-level units."
                ),
            },
        ],
    )
    profile = profile_dataframe(frame)
    cycle_summary = numeric_summary(frame["cycle_time_seconds"].to_numpy(dtype=float))
    downtime_summary = numeric_summary(frame["downtime_duration_minutes"].to_numpy(dtype=float))
    throughput = frame["produced_quantity"].astype(float) / np.maximum(
        frame["cycle_time_seconds"].astype(float), 1.0
    )
    throughput_summary = numeric_summary(throughput.to_numpy(dtype=float))
    machine_cycle = (
        frame.groupby(["machine_id", "plant_id", "production_line_id"], sort=True)[
            "cycle_time_seconds"
        ]
        .mean(numeric_only=True)
        .reset_index()
    )
    study.descriptive = {
        "dataset_profile": profile,
        "inference_units": unit_inference_metadata(
            frame,
            unit_columns=["machine_id"],
            observation_label="production_events",
        ),
        "cycle_time_seconds": {
            **cycle_summary.to_mapping(),
            **outlier_diagnostics(frame["cycle_time_seconds"]),
        },
        "cycle_time_machine_level_summary": numeric_summary(
            machine_cycle["cycle_time_seconds"].to_numpy(dtype=float)
        ).to_mapping(),
        "downtime_duration_minutes": downtime_summary.to_mapping(),
        "throughput_units_per_second_proxy": throughput_summary.to_mapping(),
        "by_plant_cycle_time": summarise_by_groups(
            frame, group_columns=["plant_id"], value_column="cycle_time_seconds"
        ),
        "by_line_cycle_time": summarise_by_groups(
            frame,
            group_columns=["plant_id", "production_line_id"],
            value_column="cycle_time_seconds",
        ),
        "by_machine_cycle_time": summarise_by_groups(
            frame,
            group_columns=["plant_id", "production_line_id", "machine_id"],
            value_column="cycle_time_seconds",
        ),
        "by_shift_downtime": summarise_by_groups(
            frame, group_columns=["shift_id"], value_column="downtime_duration_minutes"
        ),
    }
    independent_machines = len(machine_cycle)
    inferential: dict[str, Any] = {
        "cycle_time_event_mean_ci": mean_confidence_interval_independent_units(
            frame["cycle_time_seconds"].to_numpy(dtype=float),
            independent_unit_count=independent_machines,
            observation_count=len(frame),
        ).to_mapping(),
        "cycle_time_machine_mean_ci": mean_confidence_interval_independent_units(
            machine_cycle["cycle_time_seconds"].to_numpy(dtype=float),
            independent_unit_count=independent_machines,
            observation_count=independent_machines,
        ).to_mapping(),
        "evidence_class": EVIDENCE_DERIVED_STATISTIC,
    }
    if len(machine_cycle) >= 2:
        sorted_means = machine_cycle.sort_values("cycle_time_seconds")
        low_machine = str(sorted_means.iloc[0]["machine_id"])
        high_machine = str(sorted_means.iloc[-1]["machine_id"])
        low_vals = machine_cycle.loc[
            machine_cycle["machine_id"] == low_machine, "cycle_time_seconds"
        ].to_numpy(dtype=float)
        high_vals = machine_cycle.loc[
            machine_cycle["machine_id"] == high_machine, "cycle_time_seconds"
        ].to_numpy(dtype=float)
        inferential["machine_cycle_time_extremes"] = compare_two_groups_independent_units(
            low_vals,
            high_vals,
            independent_units_a=1,
            independent_units_b=1,
            group_a_label=low_machine,
            group_b_label=high_machine,
        ).to_mapping()
        low_events = frame.loc[frame["machine_id"] == low_machine, "cycle_time_seconds"].to_numpy(
            dtype=float
        )
        high_events = frame.loc[frame["machine_id"] == high_machine, "cycle_time_seconds"].to_numpy(
            dtype=float
        )
        inferential["machine_cycle_time_extremes_event_rows"] = suppressed_row_level_comparison(
            low_events,
            high_events,
            reason_code="pseudoreplication_repeated_machine_events",
            message="Event-level extremes retained for transparency only.",
            group_a_label=low_machine,
            group_b_label=high_machine,
        ).to_mapping()
        unit_counts = count_independent_units_by_group(
            machine_cycle,
            unit_columns=["machine_id"],
            group_column="plant_id",
        )
        p_values: list[float] = []
        labels: list[str] = []
        pairwise_records: list[dict[str, Any]] = []
        plant_ids = sorted(machine_cycle["plant_id"].astype(str).unique())
        for index, left_plant in enumerate(plant_ids):
            for right_plant in plant_ids[index + 1 :]:
                left_vals = machine_cycle.loc[
                    machine_cycle["plant_id"].astype(str) == left_plant, "cycle_time_seconds"
                ].to_numpy(dtype=float)
                right_vals = machine_cycle.loc[
                    machine_cycle["plant_id"].astype(str) == right_plant, "cycle_time_seconds"
                ].to_numpy(dtype=float)
                comparison = compare_two_groups_independent_units(
                    left_vals,
                    right_vals,
                    independent_units_a=int(unit_counts.get(left_plant, 0)),
                    independent_units_b=int(unit_counts.get(right_plant, 0)),
                    group_a_label=left_plant,
                    group_b_label=right_plant,
                )
                record = comparison.to_mapping()
                record["independent_machines_left"] = int(unit_counts.get(left_plant, 0))
                record["independent_machines_right"] = int(unit_counts.get(right_plant, 0))
                pairwise_records.append(record)
                if comparison.p_value is not None:
                    p_values.append(comparison.p_value)
                    labels.append(f"plant_cycle_time_{left_plant}_vs_{right_plant}")
        inferential["plant_cycle_time_pairwise_tests"] = pairwise_records
        if p_values:
            inferential["plant_cycle_time_multiple_testing"] = multiple_testing_summary(
                labels, p_values, method="benjamini_hochberg"
            )
        else:
            inferential["plant_cycle_time_multiple_testing"] = {
                "method": "benjamini_hochberg",
                "status": "suppressed",
                "reason": "no_valid_inferential_plant_comparisons",
                "independent_machines_by_plant": {
                    str(plant): int(unit_counts.get(plant, 0)) for plant in plant_ids
                },
            }
    kpi_ref = load_optional_kpi_summary(kpi_directory)
    if kpi_ref is None:
        study.unavailable_analyses.append(
            {
                "analysis": "m07_kpi_provenance_cross_check",
                "reason": "manufacturing_kpi_directory_missing_or_incomplete",
            }
        )
    else:
        study.provenance["manufacturing_kpi_validation_report"] = kpi_ref
        inferential["m07_kpi_record_counts"] = {
            "machine_record_count": kpi_ref["summary"].get("machine_record_count"),
            "measured_oee_count": kpi_ref["summary"].get("oee_measured_count"),
            "null_oee_count": kpi_ref["summary"].get("oee_null_count"),
            "limitations": (
                "OEE values depend on supplemental synthetic time evidence when used in CI profile."
            ),
        }
    study.inferential = inferential
    return study

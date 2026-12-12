"""Study D — cross-domain manufacturing relationships."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.clustering import aggregate_for_inference
from manufacturing_intelligence.industrial_eda.correlation import (
    pearson_spearman_pair_independent_units,
)
from manufacturing_intelligence.industrial_eda.definitions import (
    DISCLAIMER_OBSERVATIONAL,
    DISCLAIMER_SYNTHETIC,
    EVIDENCE_DERIVED_STATISTIC,
    EVIDENCE_HISTORICAL_SYNTHETIC,
)
from manufacturing_intelligence.industrial_eda.io import (
    load_jsonl,
    load_production_dataframe,
    load_quality_checks,
)
from manufacturing_intelligence.industrial_eda.joins import (
    temporal_alignment_summary,
    validate_join_cardinality,
)
from manufacturing_intelligence.industrial_eda.sampling_units import (
    assess_measurement_comparability,
    quality_inspection_unit_metadata,
)
from manufacturing_intelligence.industrial_eda.types import StudyResult


def _machine_column(frame: pd.DataFrame) -> str:
    for candidate in ("machine_id_qual", "machine_id", "machine_id_prod"):
        if candidate in frame.columns:
            return candidate
    raise KeyError("machine_id column not found after production-quality join")


def run_cross_domain_study(
    production_events_path: Path,
    quality_checks_path: Path,
    telemetry_path: Path | None,
) -> StudyResult:
    production, prod_prov = load_production_dataframe(production_events_path)
    quality, qual_prov = load_quality_checks(quality_checks_path)
    comparability = assess_measurement_comparability(
        quality,
        metric_column="quality_metric",
        value_column="measured_value",
    )
    study = StudyResult(
        study_id="study_d_cross_domain",
        title="Cross-domain manufacturing relationships",
        evidence_class=EVIDENCE_HISTORICAL_SYNTHETIC,
        provenance={
            "production_events": prod_prov,
            "quality_checks": qual_prov,
        },
        limitations=[
            {"code": "synthetic_only", "message": DISCLAIMER_SYNTHETIC},
            {"code": "observational", "message": DISCLAIMER_OBSERVATIONAL},
            {
                "code": "measurement_stratification",
                "message": (
                    "Cross-domain measured_value associations must be stratified by "
                    "quality_metric; pooled cross-metric correlation is invalid."
                ),
            },
        ],
    )
    batch_join = validate_join_cardinality(
        production,
        quality,
        left_key="batch_id",
        right_key="batch_id",
        join_name="production_to_quality_on_batch_id",
        max_right_matches_per_left=200,
    )
    machine_join = validate_join_cardinality(
        production,
        quality,
        left_key="machine_id",
        right_key="machine_id",
        join_name="production_to_quality_on_machine_id",
        max_right_matches_per_left=5000,
    )
    temporal = temporal_alignment_summary(
        production,
        quality,
        left_time="event_timestamp",
        right_time="inspection_timestamp",
        join_keys=["batch_id"],
    )
    merged_batches = production.merge(
        quality, on="batch_id", how="inner", suffixes=("_prod", "_qual")
    )
    pooled_suppressed: dict[str, Any] = {
        "inferential_status": "suppressed",
        "suppression_reason": comparability.get(
            "reason", "incompatible_measurement_characteristics"
        ),
        "pearson": None,
        "spearman": None,
        "limitations": [
            {
                "code": comparability.get("reason", "incompatible_measurement_characteristics"),
                "message": (
                    "Pooled cycle_time_seconds versus measured_value correlation removed "
                    "to align with Study B comparability policy."
                ),
            }
        ],
    }
    stratified_correlations: dict[str, Any] = {}
    if not merged_batches.empty:
        metrics = sorted(merged_batches["quality_metric"].dropna().astype(str).unique())
        machine_col = _machine_column(merged_batches)
        for metric in metrics:
            subset = merged_batches.loc[merged_batches["quality_metric"].astype(str) == metric]
            unit_meta = quality_inspection_unit_metadata(subset, machine_column=machine_col)
            machine_aggregate = (
                subset.groupby(machine_col, sort=True)
                .agg(
                    mean_cycle_time_seconds=("cycle_time_seconds", "mean"),
                    mean_measured_value=("measured_value", "mean"),
                )
                .reset_index()
            )
            limits = subset.groupby(machine_col, sort=True).agg(
                lower_specification_limit=("lower_specification_limit", "first"),
                upper_specification_limit=("upper_specification_limit", "first"),
            )
            correlation = pearson_spearman_pair_independent_units(
                machine_aggregate["mean_cycle_time_seconds"].to_numpy(dtype=float),
                machine_aggregate["mean_measured_value"].to_numpy(dtype=float),
                independent_unit_count=int(unit_meta["independent_unit_count"]),
                observation_count=int(unit_meta["observation_count"]),
                x_name="mean_cycle_time_seconds",
                y_name="mean_measured_value",
            )
            stratified_correlations[str(metric)] = {
                "quality_metric": str(metric),
                "unit_metadata": unit_meta,
                "specification_limits_by_machine": limits.reset_index().to_dict(orient="records"),
                "machine_level_descriptive": machine_aggregate.to_dict(orient="records"),
                "cycle_time_vs_measured_value": correlation,
            }
    study.descriptive = {
        "join_cardinality": [batch_join, machine_join],
        "temporal_alignment": temporal,
        "inner_join_batch_row_count": len(merged_batches),
        "measurement_comparability": comparability,
    }
    study.inferential = {
        "cycle_time_vs_measured_value_pooled": pooled_suppressed,
        "cycle_time_vs_measured_value_by_metric": stratified_correlations,
        "evidence_class": EVIDENCE_DERIVED_STATISTIC,
    }
    if not batch_join.get("valid"):
        study.unavailable_analyses.append(
            {
                "analysis": "batch_level_association",
                "reason": "join_cardinality_or_empty_inner_join",
            }
        )
    if telemetry_path is None or not telemetry_path.is_file():
        study.unavailable_analyses.append(
            {"analysis": "equipment_production_join", "reason": "telemetry_not_available"}
        )
        return study
    telemetry_rows, tel_prov = load_jsonl(telemetry_path)
    telemetry = pd.DataFrame(telemetry_rows)
    study.provenance["telemetry"] = tel_prov
    telemetry["measurement"] = pd.to_numeric(telemetry["measurement"], errors="coerce")
    telemetry_machine, _ = aggregate_for_inference(
        telemetry,
        unit_columns=["machine_id"],
        value_column="measurement",
    )
    production_machine = production.groupby("machine_id", sort=True).agg(
        mean_cycle_time_seconds=("cycle_time_seconds", "mean"),
        mean_downtime_minutes=("downtime_duration_minutes", "mean"),
    )
    telemetry_machine = telemetry_machine.rename(columns={"measurement": "mean_sensor_measurement"})
    equip_prod = production_machine.merge(
        telemetry_machine,
        left_index=True,
        right_on="machine_id",
        how="inner",
    )
    study.descriptive["equipment_production_inner_machines"] = len(equip_prod)
    independent_machines = len(equip_prod)
    if independent_machines >= 3:
        study.inferential["machine_mean_cycle_vs_sensor"] = pearson_spearman_pair_independent_units(
            equip_prod["mean_cycle_time_seconds"].to_numpy(dtype=float),
            equip_prod["mean_sensor_measurement"].to_numpy(dtype=float),
            independent_unit_count=independent_machines,
            observation_count=independent_machines,
            x_name="mean_cycle_time_seconds",
            y_name="mean_sensor_measurement",
        )
    else:
        correlation = pearson_spearman_pair_independent_units(
            equip_prod["mean_cycle_time_seconds"].to_numpy(dtype=float),
            equip_prod["mean_sensor_measurement"].to_numpy(dtype=float),
            independent_unit_count=independent_machines,
            observation_count=independent_machines,
            x_name="mean_cycle_time_seconds",
            y_name="mean_sensor_measurement",
        )
        study.inferential["machine_mean_cycle_vs_sensor"] = correlation
        study.unavailable_analyses.append(
            {
                "analysis": "machine_mean_cycle_vs_sensor",
                "reason": "insufficient_machines_after_aggregate_join",
            }
        )
    return study

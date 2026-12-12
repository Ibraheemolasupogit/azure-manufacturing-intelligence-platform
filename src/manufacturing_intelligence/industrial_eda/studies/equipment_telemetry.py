"""Study C — equipment telemetry and fault behaviour."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.industrial_eda.clustering import (
    aggregate_for_inference,
    repeated_observation_guard,
)
from manufacturing_intelligence.industrial_eda.definitions import (
    DISCLAIMER_OBSERVATIONAL,
    DISCLAIMER_SYNTHETIC,
    EVIDENCE_DERIVED_STATISTIC,
    EVIDENCE_RETROSPECTIVE_LABEL,
    EVIDENCE_SUPPLEMENTAL_SYNTHETIC,
)
from manufacturing_intelligence.industrial_eda.descriptive import (
    numeric_summary,
    summarise_by_groups,
)
from manufacturing_intelligence.industrial_eda.io import load_jsonl
from manufacturing_intelligence.industrial_eda.sampling_units import (
    compare_two_groups_independent_units,
    count_independent_units,
    count_independent_units_by_group,
    mean_confidence_interval_independent_units,
    suppressed_row_level_comparison,
    unit_inference_metadata,
)
from manufacturing_intelligence.industrial_eda.types import StudyResult


def run_equipment_telemetry_study(
    telemetry_path: Path | None,
    labels_path: Path | None,
) -> StudyResult:
    study = StudyResult(
        study_id="study_c_equipment_telemetry",
        title="Equipment telemetry and fault behaviour",
        evidence_class=EVIDENCE_SUPPLEMENTAL_SYNTHETIC,
        limitations=[
            {"code": "synthetic_fault_scenario", "message": DISCLAIMER_SYNTHETIC},
            {"code": "observational", "message": DISCLAIMER_OBSERVATIONAL},
            {
                "code": "retrospective_labels",
                "message": "Ground-truth labels are retrospective simulation metadata only.",
            },
        ],
    )
    if telemetry_path is None or not telemetry_path.is_file():
        study.unavailable_analyses.append(
            {
                "analysis": "telemetry_distributions",
                "reason": f"missing_telemetry: {telemetry_path}",
            }
        )
        return study
    telemetry_rows, tel_prov = load_jsonl(telemetry_path)
    telemetry = pd.DataFrame(telemetry_rows)
    study.provenance["telemetry"] = tel_prov
    telemetry["measurement"] = pd.to_numeric(telemetry["measurement"], errors="coerce")
    guard = repeated_observation_guard(
        telemetry, entity_column="machine_id", value_column="measurement"
    )
    independent_assets = count_independent_units(telemetry, ["machine_id"])
    study.descriptive = {
        "reading_guard": guard,
        "inference_units": unit_inference_metadata(
            telemetry,
            unit_columns=["machine_id"],
            observation_label="telemetry_readings",
        ),
        "sensor_type_counts": telemetry["sensor_type"]
        .value_counts(dropna=False)
        .astype(int)
        .to_dict(),
    }
    for sensor in ("temperature", "vibration"):
        subset = telemetry.loc[
            telemetry["sensor_type"].astype(str).str.lower().str.contains(sensor, regex=False)
        ]
        if subset.empty:
            study.unavailable_analyses.append(
                {"analysis": f"{sensor}_distribution", "reason": "sensor_type_not_in_dataset"}
            )
            continue
        study.descriptive[f"{sensor}_measurement_summary"] = numeric_summary(
            subset["measurement"].to_numpy(dtype=float)
        ).to_mapping()
        collapsed, collapse_meta = aggregate_for_inference(
            subset,
            unit_columns=["machine_id"],
            value_column="measurement",
            timestamp_column="timestamp",
            temporal_floor="D",
        )
        study.descriptive[f"{sensor}_machine_day_aggregation"] = collapse_meta
        study.descriptive[f"{sensor}_by_machine"] = summarise_by_groups(
            subset, group_columns=["machine_id"], value_column="measurement"
        )
        machine_days = len(collapsed)
        machines_in_sensor = count_independent_units(subset, ["machine_id"])
        inferential_key = f"{sensor}_machine_day_mean_ci"
        study.inferential[inferential_key] = mean_confidence_interval_independent_units(
            collapsed["measurement"].to_numpy(dtype=float),
            independent_unit_count=machines_in_sensor,
            observation_count=machine_days,
        ).to_mapping()
        study.inferential[f"{inferential_key}_unit_context"] = {
            "machine_day_observations": machine_days,
            "independent_machine_count": machines_in_sensor,
            "note": (
                "Machine-day aggregates may repeat the same asset across days; "
                "inferential CIs require sufficient independent machines."
            ),
        }
    study.inferential["evidence_class"] = EVIDENCE_DERIVED_STATISTIC
    if labels_path is None or not labels_path.is_file():
        study.unavailable_analyses.append(
            {"analysis": "healthy_vs_faulty_comparison", "reason": "ground_truth_labels_missing"}
        )
        return study
    label_rows, label_prov = load_jsonl(labels_path)
    labels = pd.DataFrame(label_rows)
    study.provenance["ground_truth_labels"] = {
        **label_prov,
        "evidence_class": EVIDENCE_RETROSPECTIVE_LABEL,
    }
    merged = telemetry.merge(
        labels[["sensor_event_id", "is_anomalous", "failure_observed_by_prediction_time"]],
        on="sensor_event_id",
        how="left",
    )
    merged["is_anomalous"] = merged["is_anomalous"].fillna(False).astype(bool)
    healthy = merged.loc[~merged["is_anomalous"], "measurement"].to_numpy(dtype=float)
    faulty = merged.loc[merged["is_anomalous"], "measurement"].to_numpy(dtype=float)
    inferential_compare: dict[str, Any] = suppressed_row_level_comparison(
        healthy,
        faulty,
        reason_code="pseudoreplication_row_level_readings",
        message=(
            "Telemetry readings are repeated measures on the same assets; "
            "row-level p-values are not supported."
        ),
        group_a_label="healthy_readings",
        group_b_label="anomalous_readings",
    ).to_mapping()
    machine_means = (
        merged.groupby(["machine_id", "is_anomalous"], dropna=False)["measurement"]
        .mean(numeric_only=True)
        .reset_index()
    )
    unit_counts_by_label = count_independent_units_by_group(
        merged,
        unit_columns=["machine_id"],
        group_column="is_anomalous",
    )
    study.descriptive["healthy_vs_anomalous_unit_counts"] = {
        "independent_machines_by_label": {
            str(key): value for key, value in unit_counts_by_label.items()
        },
        "total_independent_machines": independent_assets,
        "machine_mean_rows": len(machine_means),
    }
    healthy_machines = machine_means.loc[~machine_means["is_anomalous"], "measurement"].to_numpy(
        dtype=float
    )
    faulty_machines = machine_means.loc[machine_means["is_anomalous"], "measurement"].to_numpy(
        dtype=float
    )
    inferential_compare["machine_level"] = compare_two_groups_independent_units(
        healthy_machines,
        faulty_machines,
        independent_units_a=int(unit_counts_by_label.get(False, 0)),
        independent_units_b=int(unit_counts_by_label.get(True, 0)),
        group_a_label="healthy_machine_means",
        group_b_label="anomalous_machine_means",
    ).to_mapping()
    study.inferential["healthy_vs_anomalous_measurement"] = inferential_compare
    return study

"""Study B — manufacturing quality analytics."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_eda.correlation import (
    correlation_matrix_independent_units,
)
from manufacturing_intelligence.industrial_eda.definitions import (
    DISCLAIMER_OBSERVATIONAL,
    DISCLAIMER_SYNTHETIC,
    EVIDENCE_DERIVED_STATISTIC,
    EVIDENCE_HISTORICAL_SYNTHETIC,
)
from manufacturing_intelligence.industrial_eda.descriptive import (
    numeric_summary,
    profile_dataframe,
    summarise_by_groups,
)
from manufacturing_intelligence.industrial_eda.io import (
    load_optional_capability_summary,
    load_quality_checks,
)
from manufacturing_intelligence.industrial_eda.sampling_units import (
    assess_measurement_comparability,
    mean_confidence_interval_independent_units,
    quality_inspection_unit_metadata,
)
from manufacturing_intelligence.industrial_eda.types import StudyResult


def run_manufacturing_quality_study(
    quality_checks_path: Path,
    *,
    quality_analytics_directory: Path | None,
) -> StudyResult:
    frame, provenance = load_quality_checks(quality_checks_path)
    frame = frame.copy()
    frame["defect_rate"] = frame["defective_units"].astype(float) / np.maximum(
        frame["sample_size"].astype(float), 1.0
    )
    comparability = assess_measurement_comparability(
        frame,
        metric_column="quality_metric",
        value_column="measured_value",
    )
    study = StudyResult(
        study_id="study_b_manufacturing_quality",
        title="Manufacturing quality",
        evidence_class=EVIDENCE_HISTORICAL_SYNTHETIC,
        provenance={"quality_checks": provenance},
        limitations=[
            {"code": "synthetic_only", "message": DISCLAIMER_SYNTHETIC},
            {"code": "observational", "message": DISCLAIMER_OBSERVATIONAL},
            {
                "code": "inspection_grain",
                "message": (
                    "Inspection-level rows may repeat machines and products; "
                    "unique batch identifiers do not establish statistical independence."
                ),
            },
        ],
    )
    if not comparability.get("pooling_allowed"):
        study.limitations.append(
            {
                "code": comparability.get("reason", "incompatible_measurements"),
                "message": comparability.get(
                    "guidance",
                    "Pooled measured_value inference suppressed; "
                    "metrics are not directly comparable.",
                ),
            }
        )
    defect_by_product = (
        frame.groupby(["product_id", "quality_metric"], sort=True)["defect_rate"]
        .mean()
        .reset_index()
    )
    row_summary = numeric_summary(frame["measured_value"].to_numpy(dtype=float)).to_mapping()
    study.descriptive = {
        "dataset_profile": profile_dataframe(frame),
        "measurement_comparability": comparability,
        "measured_value_summary": {
            **row_summary,
            "cross_metric_mean_valid": False,
            "invalidation_reason": "incompatible_measurement_characteristics",
            "reportable_mean": None,
            "descriptive_row_mean_note": (
                "Do not interpret the row-level mean across distinct quality metrics; "
                f"descriptive-only reference was {row_summary.get('mean')}."
                if row_summary.get("mean") is not None
                else "Row-level mean across metrics is not reportable."
            ),
        },
        "defect_rate_summary": numeric_summary(
            frame["defect_rate"].to_numpy(dtype=float)
        ).to_mapping(),
        "rejection_counts_by_severity": (
            frame.groupby("severity", sort=True)["defective_units"].sum().astype(int).to_dict()
        ),
        "by_product_defect_rate": defect_by_product.to_dict(orient="records"),
        "process_variability_by_metric": summarise_by_groups(
            frame, group_columns=["quality_metric"], value_column="measured_value"
        ),
    }
    pooled_mapping = {
        "method": "student_t_mean",
        "point_estimate": None,
        "lower": None,
        "upper": None,
        "inferential_status": "suppressed",
        "suppression_reason": comparability.get(
            "reason", "incompatible_measurement_characteristics"
        ),
        "sample_size": len(frame),
        "limitations": [
            {
                "code": comparability.get("reason", "incompatible_measurement_characteristics"),
                "message": comparability.get(
                    "guidance",
                    "Pooled measured_value inference suppressed.",
                ),
            }
        ],
    }
    stratified_cis: dict[str, Any] = {}
    correlations_by_metric: dict[str, Any] = {}
    for metric in sorted(frame["quality_metric"].dropna().astype(str).unique()):
        subset = frame.loc[frame["quality_metric"].astype(str) == metric]
        unit_meta = quality_inspection_unit_metadata(subset)
        machine_means = (
            subset.groupby("machine_id", sort=True)["measured_value"]
            .mean(numeric_only=True)
            .to_numpy(dtype=float)
        )
        stratified_cis[str(metric)] = {
            "unit_metadata": unit_meta,
            "machine_level_descriptive_mean": (
                float(np.mean(machine_means)) if machine_means.size else None
            ),
            "mean_ci": mean_confidence_interval_independent_units(
                machine_means,
                independent_unit_count=int(unit_meta["independent_unit_count"]),
                observation_count=int(unit_meta["observation_count"]),
            ).to_mapping(),
        }
        correlations_by_metric[str(metric)] = {
            "unit_metadata": unit_meta,
            "inspection_row_pairs": correlation_matrix_independent_units(
                subset,
                ["measured_value", "defect_rate", "sample_size", "defective_units"],
                independent_unit_count=int(unit_meta["independent_unit_count"]),
                observation_count=int(unit_meta["observation_count"]),
            ),
        }
    inferential: dict[str, Any] = {
        "measured_value_pooled_mean_ci": pooled_mapping,
        "measured_value_mean_ci_by_metric": stratified_cis,
        "process_quality_correlations_by_metric": correlations_by_metric,
        "evidence_class": EVIDENCE_DERIVED_STATISTIC,
    }
    capability = load_optional_capability_summary(quality_analytics_directory)
    if capability is None:
        study.unavailable_analyses.append(
            {
                "analysis": "spc_capability_reuse",
                "reason": "quality_analytics_output_not_present_at_study_time",
            }
        )
    else:
        study.provenance["process_capability"] = capability
        inferential["spc_capability_reuse"] = {
            "preview_row_count": len(capability.get("preview", [])),
            "source_path": capability.get("path"),
            "source_sha256": capability.get("sha256"),
            "quality_manifest_sha256": capability.get("quality_manifest_sha256"),
            "note": (
                "SPC and capability statistics are produced by the governed "
                "quality analytics pipeline; EDA references outputs only."
            ),
        }
    study.inferential = inferential
    return study

"""Industrial anomaly evaluation pipeline."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError, PipelineExecutionError
from manufacturing_intelligence.features.industrial import (
    build_industrial_features,
    model_feature_columns,
)
from manufacturing_intelligence.features.io import labels_dataframe, telemetry_dataframe
from manufacturing_intelligence.features.partitioning import (
    build_chronological_partitions,
    partition_assets,
    slice_partition,
)
from manufacturing_intelligence.industrial_anomaly.attrition import build_attrition_report
from manufacturing_intelligence.industrial_anomaly.baselines import (
    build_operational_scores,
    score_batch_diagnostic_isolation_forest,
)
from manufacturing_intelligence.industrial_anomaly.config import (
    AnomalyEvaluationConfig,
    load_anomaly_evaluation_config,
)
from manufacturing_intelligence.industrial_anomaly.evaluation import (
    COMBINED_DECISION_RULE,
    DEFAULT_EVALUATION_UNIT,
    evaluate_scores,
    join_evaluation_frame,
)
from manufacturing_intelligence.industrial_anomaly.label_maturity import (
    AnomalyLabelMaturityPolicy,
    apply_anomaly_label_maturity,
    default_evaluation_cutoff,
    resolve_observation_window_end,
)
from manufacturing_intelligence.industrial_anomaly.manifest import write_manifest


@dataclass(frozen=True)
class AnomalyEvaluationResult:
    run_id: str
    output_directory: Path
    rows_scored: int
    report_path: Path


def run_anomaly_evaluation(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> AnomalyEvaluationResult:
    config = load_anomaly_evaluation_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    allow_overwrite = config.paths.overwrite if overwrite is None else overwrite
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise PipelineExecutionError(
            f"Output directory is not empty: {out_dir}. Pass overwrite=True to replace."
        )
    if allow_overwrite and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if not config.paths.telemetry_path.is_file():
        raise DataContractError(f"Telemetry file not found: {config.paths.telemetry_path}")
    if not config.paths.labels_path.is_file():
        raise DataContractError(f"Labels file not found: {config.paths.labels_path}")

    telemetry = telemetry_dataframe(config.paths.telemetry_path)
    labels = labels_dataframe(config.paths.labels_path)
    features = build_industrial_features(telemetry, config.features)
    partition = build_chronological_partitions(
        features,
        train_fraction=config.partitioning.train_fraction,
        calibration_fraction=config.partitioning.calibration_fraction,
    )
    asset_partition = partition_assets(
        features,
        unseen_fraction=config.partitioning.unseen_asset_fraction,
        random_seed=config.models.random_seed,
    )
    known_assets = set(asset_partition.known_assets)
    known_features = features[features["machine_id"].astype(str).isin(known_assets)].copy()

    operational_scores, bundle, z_cal, if_threshold = build_operational_scores(
        known_features,
        partition,
        settings=config.features,
        random_seed=config.models.random_seed,
        contamination=config.models.contamination,
        n_estimators=config.models.n_estimators,
        initial_z_threshold=config.models.initial_robust_z_threshold,
        target_fpr=config.models.calibration_target_false_positive_rate,
    )
    eval_features = slice_partition(known_features, partition, "evaluation")
    batch_scores = pd.DataFrame()
    if config.models.enable_batch_diagnostic:
        batch_scores = score_batch_diagnostic_isolation_forest(
            eval_features,
            settings=config.features,
            contamination=config.models.contamination,
            random_seed=config.models.random_seed,
            n_estimators=config.models.n_estimators,
        )
        operational_scores = operational_scores.merge(
            batch_scores[
                [
                    "sensor_event_id",
                    "isolation_forest_anomaly_flag",
                    "isolation_forest_status",
                    "scoring_regime",
                ]
            ].rename(
                columns={
                    "isolation_forest_anomaly_flag": "batch_diagnostic_if_flag",
                    "isolation_forest_status": "batch_diagnostic_if_status",
                    "scoring_regime": "batch_diagnostic_regime",
                }
            ),
            on="sensor_event_id",
            how="left",
        )

    eval_frame = join_evaluation_frame(
        operational_scores,
        labels,
        eval_features,
        unit=DEFAULT_EVALUATION_UNIT,
    )
    window_end = resolve_observation_window_end(
        explicit=config.evaluation.observation_window_end,
        manifest_path=str(config.paths.fault_manifest_path)
        if config.paths.fault_manifest_path
        else None,
        labels=labels,
    )
    eval_times = pd.to_datetime(eval_features["observation_time"], utc=True)
    eval_partition_end = eval_times.max() if not eval_times.empty else window_end
    cutoff_explicit = config.evaluation.evaluation_cutoff
    cutoff = (
        pd.Timestamp(cutoff_explicit, tz="UTC")
        if cutoff_explicit
        else default_evaluation_cutoff(window_end, eval_partition_end)
    )
    maturity_policy = AnomalyLabelMaturityPolicy(
        evaluation_cutoff=cutoff,
        observation_window_end=window_end,
        description=(
            "Retrospective bounded evaluation: regime is_anomalous labels mature at "
            "observation_time; censored negatives mature when evaluation_cutoff reaches "
            "observation_window_end."
        ),
    )
    eval_frame = apply_anomaly_label_maturity(eval_frame, maturity_policy)
    metrics_mask = eval_frame["anomaly_label_matured"] & ~eval_frame["feature_warmup_flag"]
    metrics_frame = eval_frame.loc[metrics_mask]
    evaluation_report = evaluate_scores(eval_frame, exclude_warmup=True)
    evaluation_report["label_maturity_policy"] = maturity_policy.to_dict()
    evaluation_report["attrition"] = build_attrition_report(
        operational_scores,
        eval_frame,
        metrics_frame,
    )
    evaluation_report["combined_decision_rule"] = COMBINED_DECISION_RULE
    evaluation_report["partition"] = partition.to_dict()
    evaluation_report["asset_partition"] = asset_partition.to_dict()
    evaluation_report["known_asset_evaluation_only"] = True
    held_out = list(asset_partition.unseen_assets)
    evaluation_report["unseen_asset_generalisation"] = {
        "capability": "supported via partition_assets holdout",
        "validated": bool(held_out) and config.partitioning.unseen_asset_fraction > 0,
        "evaluated": False,
        "reason": (
            "No unseen-asset scoring or metrics in this profile"
            if not held_out
            else (
                "Held-out assets excluded from known-asset training; "
                "generalisation metrics not computed"
            )
        ),
        "held_out_assets": held_out,
    }

    scores_path = out_dir / "operational_anomaly_scores.jsonl"
    _write_jsonl(scores_path, operational_scores)
    features_path = out_dir / "industrial_features_eval_partition.jsonl"
    _write_jsonl(features_path, eval_features)
    report_path = out_dir / config.paths.report_path.name
    report_path.write_text(
        json.dumps(evaluation_report, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    model_metadata = {
        "feature_columns": model_feature_columns(config.features),
        "asset_grain": list(config.features.asset_grain),
        "robust_zscore_threshold": z_cal.threshold,
        "isolation_forest_threshold": if_threshold,
        "isolation_forest": {
            "n_estimators": config.models.n_estimators,
            "contamination": config.models.contamination,
            "random_seed": config.models.random_seed,
            "fitted_groups": len(bundle.if_models),
        },
        "minimum_warmup_observations": config.features.minimum_warmup_observations,
        "td1_remediation": {
            "operational_isolation_forest": "train_partition_fit_calibration_threshold_eval_score",
            "legacy_batch_diagnostic": "optional batch_diagnostic_if_* columns on eval partition",
        },
    }
    run_id = _run_id(config.profile_version)
    write_manifest(
        config,
        run_id=run_id,
        partition=partition.to_dict(),
        asset_partition=asset_partition.to_dict(),
        model_metadata=model_metadata,
        evaluation_summary=evaluation_report,
        artefact_paths={
            "operational_anomaly_scores": scores_path,
            "evaluation_report": report_path,
            "eval_partition_features": features_path,
        },
        output_directory=out_dir,
    )
    definition_path = out_dir / "feature_definitions.json"
    definition_path.write_text(
        json.dumps(_feature_contract(config), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return AnomalyEvaluationResult(
        run_id=run_id,
        output_directory=out_dir,
        rows_scored=len(operational_scores),
        report_path=report_path,
    )


def _feature_contract(config: AnomalyEvaluationConfig) -> dict[str, Any]:
    return {
        "profile_version": config.profile_version,
        "asset_grain": list(config.features.asset_grain),
        "temporal_contract": (
            "All rolling, lag, and baseline features use observations strictly before "
            "the current timestamp within each asset grain."
        ),
        "columns": model_feature_columns(config.features),
        "warmup_policy": {
            "minimum_observations": config.features.minimum_warmup_observations,
            "field": "feature_warmup_flag",
        },
        "forbidden_in_features": sorted(
            {
                "is_anomalous",
                "failure_observed_by_prediction_time",
                "remaining_useful_life_hours",
                "time_to_failure_hours",
            }
        ),
    }


def _write_jsonl(path: Path, frame: pd.DataFrame) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for record in frame.to_dict(orient="records"):
            handle.write(json.dumps(record, sort_keys=True, default=str))
            handle.write("\n")


def _run_id(profile_version: str) -> str:
    stamp = datetime.now(tz=UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"anomaly-eval-{profile_version}-{stamp}"

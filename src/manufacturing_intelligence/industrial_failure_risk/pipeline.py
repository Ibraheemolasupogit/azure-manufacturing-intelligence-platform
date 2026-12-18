"""Industrial failure-risk modelling pipeline."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError, PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.features.io import labels_dataframe, read_jsonl, telemetry_dataframe
from manufacturing_intelligence.features.partitioning import (
    build_chronological_partitions,
    partition_assets,
    slice_partition,
)
from manufacturing_intelligence.industrial_failure_risk.baselines import (
    baseline_metadata,
    majority_class_probability,
    score_heuristic_point_in_time,
    score_majority_baseline,
)
from manufacturing_intelligence.industrial_failure_risk.calibration import (
    maybe_calibrate,
    predict_calibrated,
)
from manufacturing_intelligence.industrial_failure_risk.config import (
    FailureRiskConfig,
    load_failure_risk_config,
)
from manufacturing_intelligence.industrial_failure_risk.evaluation import (
    build_evaluation_frame,
    comparison_table,
    compute_lead_times,
    eligible_eval_rows,
    evaluate_binary_predictions,
    outperform_claim,
)
from manufacturing_intelligence.industrial_failure_risk.features import (
    assert_frame_excludes_forbidden,
    build_failure_risk_features,
    failure_risk_feature_columns,
)
from manufacturing_intelligence.industrial_failure_risk.labels import (
    HorizonLabelPolicy,
    assign_prospective_labels,
    build_machine_failure_context,
    resolve_observation_window_end,
)
from manufacturing_intelligence.industrial_failure_risk.manifest import write_manifest
from manufacturing_intelligence.industrial_failure_risk.models import (
    fit_logistic_regression,
    fit_random_forest,
)
from manufacturing_intelligence.industrial_failure_risk.reporting import write_markdown_report
from manufacturing_intelligence.industrial_failure_risk.run_identity import failure_risk_run_id


@dataclass(frozen=True)
class FailureRiskResult:
    run_id: str
    output_directory: Path
    rows_labeled: int


def run_failure_risk_evaluation(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> FailureRiskResult:
    config = load_failure_risk_config(config_path)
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
    if not config.paths.reliability_observations_path.is_file():
        raise DataContractError(
            f"Reliability observations not found: {config.paths.reliability_observations_path}"
        )

    input_hashes = {
        "telemetry": sha256_file(config.paths.telemetry_path),
        "labels": sha256_file(config.paths.labels_path),
        "reliability_observations": sha256_file(config.paths.reliability_observations_path),
    }
    if config.paths.fault_manifest_path and config.paths.fault_manifest_path.is_file():
        input_hashes["fault_manifest"] = sha256_file(config.paths.fault_manifest_path)

    telemetry = telemetry_dataframe(config.paths.telemetry_path)
    labels = labels_dataframe(config.paths.labels_path)
    features = build_failure_risk_features(telemetry, config.features)
    feature_columns = failure_risk_feature_columns(config.features)

    window_end = resolve_observation_window_end(
        explicit=config.evaluation.observation_window_end,
        manifest_path=str(config.paths.fault_manifest_path)
        if config.paths.fault_manifest_path
        else None,
        labels=labels,
    )
    label_policy = HorizonLabelPolicy(
        prediction_horizon_hours=config.evaluation.prediction_horizon_hours,
        observation_window_end=window_end,
        description="Failure within (prediction_time, prediction_time + H] at observation time.",
    )
    reliability_rows = read_jsonl(config.paths.reliability_observations_path)
    machine_context = build_machine_failure_context(reliability_rows)
    merged = build_evaluation_frame(features, labels)
    labeled = assign_prospective_labels(
        merged, policy=label_policy, machine_context=machine_context
    )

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
    known = labeled[labeled["machine_id"].astype(str).isin(known_assets)].copy()

    train_cutoff = pd.Timestamp(partition.train_end, tz="UTC")
    cal_cutoff = pd.Timestamp(partition.calibration_end, tz="UTC")
    eval_cutoff = pd.Timestamp(
        config.evaluation.evaluation_cutoff or partition.evaluation_end,
        tz="UTC",
    )
    known["training_eligible"] = _training_eligible(known, train_cutoff)
    known["calibration_eligible"] = _calibration_eligible(known, cal_cutoff, train_cutoff)

    train_frame = slice_partition(known.loc[known["training_eligible"]].copy(), partition, "train")
    cal_frame = known.loc[known["calibration_eligible"]].copy()
    cal_frame = slice_partition(cal_frame, partition, "calibration")
    eval_frame = slice_partition(known, partition, "evaluation")
    eval_frame = eligible_eval_rows(eval_frame, evaluation_cutoff=eval_cutoff)

    unseen_eval = pd.DataFrame()
    if asset_partition.unseen_assets:
        unseen = labeled[
            labeled["machine_id"].astype(str).isin(asset_partition.unseen_assets)
        ].copy()
        unseen_eval = eligible_eval_rows(unseen, evaluation_cutoff=eval_cutoff)

    train_labels = (train_frame["failure_within_horizon"]).astype(int).to_numpy()
    majority_prob = majority_class_probability(train_labels) if len(train_labels) else 0.0

    logistic = fit_logistic_regression(
        train_frame,
        train_labels,
        feature_columns=feature_columns,
        random_seed=config.models.random_seed,
    )
    forest = None
    if config.models.enable_random_forest:
        forest = fit_random_forest(
            train_frame,
            train_labels,
            feature_columns=feature_columns,
            random_seed=config.models.random_seed,
            n_estimators=config.models.random_forest_estimators,
        )

    model_results: list[dict[str, Any]] = []
    prediction_rows: list[pd.DataFrame] = []

    for name, scores, _bundle in _score_candidates(
        eval_frame,
        feature_columns,
        majority_prob,
        logistic,
        forest,
        cal_frame,
        config,
    ):
        metrics = evaluate_binary_predictions(
            eval_frame,
            scores,
            model_name=name,
            decision_threshold=config.models.decision_threshold,
        )
        if not eval_frame.empty:
            lead = compute_lead_times(
                eval_frame,
                scores,
                decision_threshold=config.models.decision_threshold,
                machine_context=machine_context,
            )
            metrics["lead_time_hours_median"] = lead.get("lead_time_hours_median")
            metrics["lead_time_status"] = lead.get("status")
        model_results.append(metrics)
        if not eval_frame.empty:
            prediction_rows.append(
                eval_frame.assign(
                    model_name=name,
                    failure_risk_probability=scores,
                    predicted_positive=scores >= config.models.decision_threshold,
                )
            )

    table = comparison_table(model_results)
    claim = outperform_claim(table)
    attrition = _attrition_report(labeled, train_frame, cal_frame, eval_frame, unseen_eval)

    predictions_path = out_dir / "predictions" / "failure_risk_predictions.jsonl"
    predictions_path.parent.mkdir(parents=True, exist_ok=True)
    if prediction_rows:
        pd.concat(prediction_rows, ignore_index=True).to_json(
            predictions_path,
            orient="records",
            lines=True,
            date_format="iso",
        )
    else:
        predictions_path.write_text("", encoding="utf-8")

    comparison_path = out_dir / "reports" / "model_comparison.json"
    evaluation_path = out_dir / "reports" / "failure_risk_evaluation.json"
    attrition_path = out_dir / "reports" / "cohort_attrition.json"
    comparison_path.parent.mkdir(parents=True, exist_ok=True)
    comparison_path.write_text(
        json.dumps(
            {"models": table, "outperform_claim": claim, "baselines": baseline_metadata()},
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    evaluation_path.write_text(
        json.dumps(
            {"held_out": model_results, "asset_disjoint_eval_rows": len(unseen_eval)},
            indent=2,
            sort_keys=True,
        ),
        encoding="utf-8",
    )
    attrition_path.write_text(json.dumps(attrition, indent=2, sort_keys=True), encoding="utf-8")

    run_id = failure_risk_run_id(config, input_hashes)
    runtime_metadata = {"executed_at_utc": datetime.now(tz=UTC).isoformat()}
    artefact_paths = {
        "failure_risk_predictions": predictions_path,
        "model_comparison": comparison_path,
        "failure_risk_evaluation": evaluation_path,
        "cohort_attrition": attrition_path,
    }
    report_path = out_dir / "reports" / "failure_risk_report.md"
    if config.write_markdown_report:
        write_markdown_report(
            output_path=report_path,
            run_id=run_id,
            config=config,
            label_policy=label_policy.to_dict(),
            attrition=attrition,
            comparison=table,
            claim=claim,
        )
        artefact_paths["failure_risk_report"] = report_path

    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        partition=partition.to_dict(),
        asset_partition=asset_partition.to_dict(),
        label_policy=label_policy.to_dict(),
        evaluation_summary={
            "rows_evaluated": len(eval_frame),
            "outperform_claim": claim,
        },
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
    )
    return FailureRiskResult(run_id=run_id, output_directory=out_dir, rows_labeled=len(labeled))


def _score_candidates(
    eval_frame: pd.DataFrame,
    feature_columns: list[str],
    majority_prob: float,
    logistic: Any,
    forest: Any,
    cal_frame: pd.DataFrame,
    config: FailureRiskConfig,
) -> Iterator[tuple[str, np.ndarray, Any]]:
    matrix_eval = eval_frame.loc[:, feature_columns].to_numpy(dtype=float)
    assert_frame_excludes_forbidden(eval_frame.loc[:, feature_columns])
    yield "majority_baseline", score_majority_baseline(majority_prob, len(eval_frame)), None
    yield (
        "heuristic_point_in_time",
        score_heuristic_point_in_time(eval_frame),
        None,
    )
    cal_matrix = (
        cal_frame.loc[:, feature_columns].to_numpy(dtype=float)
        if len(cal_frame)
        else np.empty((0, len(feature_columns)))
    )
    cal_labels = (
        cal_frame["failure_within_horizon"].astype(int).to_numpy()
        if len(cal_frame)
        else np.array([])
    )
    for bundle in (logistic, forest):
        if bundle is None:
            continue
        train_matrix = matrix_eval
        raw = bundle.predict_proba(train_matrix)
        if raw is None:
            yield bundle.name, np.zeros(len(eval_frame)), bundle
            continue
        calibration = maybe_calibrate(
            bundle,
            calibration_features=cal_matrix,
            calibration_labels=cal_labels,
            method=config.models.calibration_method,
        )
        calibrated = predict_calibrated(calibration, matrix_eval)
        scores = calibrated if calibrated is not None else raw
        yield bundle.name, scores, bundle


def _training_eligible(frame: pd.DataFrame, cutoff: pd.Timestamp) -> pd.Series:
    maturity = pd.to_datetime(frame["horizon_outcome_maturity_time"], utc=True, errors="coerce")
    observation = pd.to_datetime(frame["observation_time"], utc=True)
    return (
        frame["prospective_exclusion_reason"].eq("included")
        & maturity.notna()
        & (maturity <= cutoff)
        & (observation <= cutoff)
        & (~frame["feature_warmup_flag"].astype(bool))
    )


def _calibration_eligible(
    frame: pd.DataFrame, cutoff: pd.Timestamp, train_cutoff: pd.Timestamp
) -> pd.Series:
    maturity = pd.to_datetime(frame["horizon_outcome_maturity_time"], utc=True, errors="coerce")
    observation = pd.to_datetime(frame["observation_time"], utc=True)
    return (
        frame["prospective_exclusion_reason"].eq("included")
        & maturity.notna()
        & (maturity <= cutoff)
        & (observation > train_cutoff)
        & (observation <= cutoff)
        & (~frame["feature_warmup_flag"].astype(bool))
    )


def _attrition_report(
    labeled: pd.DataFrame,
    train: pd.DataFrame,
    cal: pd.DataFrame,
    eval_frame: pd.DataFrame,
    unseen_eval: pd.DataFrame,
) -> dict[str, Any]:
    return {
        "total_scored_rows": len(labeled),
        "prospective_positive_rows": int((labeled["prospective_label"] == "positive").sum()),
        "prospective_negative_rows": int((labeled["prospective_label"] == "negative").sum()),
        "prospective_indeterminate_rows": int(
            (labeled["prospective_label"] == "indeterminate").sum()
        ),
        "train_eligible_rows": len(train),
        "calibration_eligible_rows": len(cal),
        "evaluation_eligible_rows": len(eval_frame),
        "asset_disjoint_evaluation_rows": len(unseen_eval),
        "independent_machines": int(labeled["machine_id"].astype(str).nunique()),
    }

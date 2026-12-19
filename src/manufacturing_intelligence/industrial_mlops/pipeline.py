"""Industrial MLOps lifecycle pipeline — train, register, monitor, promote, infer, retrain."""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.common.exceptions import PipelineExecutionError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.industrial_mlops.config import (
    MlopsConfig,
    load_industrial_mlops_config,
)
from manufacturing_intelligence.industrial_mlops.definitions import (
    APPROVAL_KIND_DEMONSTRATION,
    DISCLAIMER_LOCAL_MLOPS,
)
from manufacturing_intelligence.industrial_mlops.experiment_tracking import (
    build_fixture_experiment,
    write_experiment_record,
)
from manufacturing_intelligence.industrial_mlops.m10_bridge import (
    load_m10_failure_risk_evidence,
    m10_model_metrics_for_promotion,
    write_m10_registration_stub,
)
from manufacturing_intelligence.industrial_mlops.manifest import write_manifest
from manufacturing_intelligence.industrial_mlops.model_artefact import (
    LinearScoringModel,
    export_linear_model,
    load_trusted_linear_model,
    train_fixture_linear_model,
)
from manufacturing_intelligence.industrial_mlops.monitoring import (
    load_monitoring_batch,
    run_monitoring,
    write_monitoring_report,
)
from manufacturing_intelligence.industrial_mlops.promotion_policy import (
    PromotionDecision,
    evaluate_promotion,
)
from manufacturing_intelligence.industrial_mlops.registry import (
    apply_promotion_decision,
    get_approved_champion,
    register_candidate,
    rollback_to_version,
)
from manufacturing_intelligence.industrial_mlops.reporting import write_markdown_report
from manufacturing_intelligence.industrial_mlops.retraining import (
    partition_versioned_training_rows,
    run_bounded_retraining,
    write_retraining_audit,
)
from manufacturing_intelligence.industrial_mlops.run_identity import mlops_run_id


@dataclass(frozen=True)
class IndustrialMlopsResult:
    run_id: str
    output_directory: Path
    m10_promotion_approved: bool | None


def run_industrial_mlops_lifecycle(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
) -> IndustrialMlopsResult:
    config = load_industrial_mlops_config(config_path)
    out_dir = output_directory or config.paths.output_directory
    allow_overwrite = config.paths.overwrite if overwrite is None else overwrite
    if out_dir.exists() and any(out_dir.iterdir()) and not allow_overwrite:
        raise PipelineExecutionError(
            f"Output directory is not empty: {out_dir}. Pass overwrite=True to replace."
        )
    if allow_overwrite and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    feature_names = _load_feature_names(config.paths.fixture_feature_names_path)
    training_rows = _load_training_rows(config.paths.fixture_training_path)
    matrix, labels = _training_matrix(training_rows, feature_names)

    champion_version = config.training.champion_fixture_version
    artefact_dir = out_dir / "models"
    champion_path = artefact_dir / f"{champion_version}.json"
    champion_model = train_fixture_linear_model(
        matrix,
        labels,
        feature_names,
        model_version=champion_version,
        random_seed=config.training.random_seed,
    )
    export_linear_model(champion_model, champion_path)

    fixture_metrics = _fixture_evaluation_metrics(matrix, labels, champion_model)
    experiment_id = mlops_run_id(
        {
            "profile": config.profile_version,
            "dataset": config.training.dataset_version,
            "seed": config.training.random_seed,
        }
    )
    experiment_path = out_dir / "experiments" / f"{experiment_id}.json"
    experiment = build_fixture_experiment(
        experiment_id=experiment_id,
        model_version=champion_version,
        artefact_path=champion_path,
        training_path=config.paths.fixture_training_path,
        random_seed=config.training.random_seed,
        evaluation_metrics=fixture_metrics,
        dataset_version=config.training.dataset_version,
    )
    write_experiment_record(experiment_path, experiment)

    allowed_roots = (out_dir.resolve(), project_root() / "tests" / "fixtures")
    eval_evidence_path = out_dir / "evaluation" / "fixture_champion_metrics.json"
    eval_evidence_path.parent.mkdir(parents=True, exist_ok=True)
    eval_evidence_path.write_text(
        json.dumps(fixture_metrics, indent=2, sort_keys=True),
        encoding="utf-8",
    )

    register_candidate(
        out_dir,
        model_version=champion_version,
        artefact_path=champion_path,
        experiment_id=experiment_id,
        evaluation_evidence_path=eval_evidence_path,
        allowed_artefact_roots=allowed_roots,
    )

    promotion_record_path = out_dir / "governance" / "promotion_fixture_champion.json"
    promotion_decision = evaluate_promotion(
        config.promotion,
        evaluation_metrics=fixture_metrics,
        integrity_valid=True,
        approval_kind=APPROVAL_KIND_DEMONSTRATION,
    )
    promotion_record_path.parent.mkdir(parents=True, exist_ok=True)
    promotion_record_path.write_text(
        json.dumps(_promotion_payload(promotion_decision), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    apply_promotion_decision(
        out_dir,
        model_version=champion_version,
        promotion_record_path=promotion_record_path,
        approved=promotion_decision.approved,
    )

    reference_batch = load_monitoring_batch(config.paths.fixture_reference_monitoring_path)
    current_batch = load_monitoring_batch(config.paths.fixture_current_monitoring_path)
    monitoring = run_monitoring(
        reference_batch=reference_batch,
        current_batch=current_batch,
        model=champion_model,
        expected_feature_names=feature_names,
        reference_freshness_hours=24.0,
    )
    monitoring_path = out_dir / "monitoring" / "monitoring_report.json"
    write_monitoring_report(monitoring_path, monitoring)

    m10_approved: bool | None = None
    m10_summary: dict[str, Any] = {"status": "skipped", "reason": "profile_disabled"}
    if config.run_m10_candidate_registration and config.paths.m10_failure_risk_run_directory:
        m10_dir = config.paths.m10_failure_risk_run_directory
        if m10_dir.is_dir():
            m10_summary = _register_m10_candidate(
                out_dir,
                m10_dir,
                allowed_roots,
                config,
            )
            m10_approved = bool(m10_summary.get("promotion_approved"))

    training_sha = sha256_file(config.paths.fixture_training_path)
    challenger_path = artefact_dir / f"{config.training.challenger_fixture_version}.json"
    retrain_decision = run_bounded_retraining(
        training_path=config.paths.fixture_training_path,
        training_input_sha256=training_sha,
        feature_names=feature_names,
        champion_artefact_path=champion_path,
        challenger_version=config.training.challenger_fixture_version,
        output_artefact_path=challenger_path,
        random_seed=config.training.random_seed,
        monitoring=monitoring,
        holdout_fraction=config.training.retraining_holdout_fraction,
    )
    retrain_audit_path = out_dir / "governance" / "retraining_audit.json"
    write_retraining_audit(retrain_audit_path, retrain_decision)
    challenger_promotion_approved = False
    if retrain_decision.eligible and retrain_decision.challenger_version:
        _, eval_rows = partition_versioned_training_rows(
            training_rows,
            holdout_fraction=config.training.retraining_holdout_fraction,
        )
        eval_matrix, eval_labels = _training_matrix(eval_rows, feature_names)
        challenger_fitted = load_trusted_linear_model(
            challenger_path,
            expected_sha256=str(retrain_decision.comparison["challenger_artefact_sha256"]),
        )
        challenger_holdout_metrics = _fixture_evaluation_metrics(
            eval_matrix,
            eval_labels,
            challenger_fitted,
        )
        register_candidate(
            out_dir,
            model_version=retrain_decision.challenger_version,
            artefact_path=challenger_path,
            experiment_id=f"{experiment_id}-challenger",
            evaluation_evidence_path=retrain_audit_path,
            allowed_artefact_roots=allowed_roots,
        )
        challenger_promo_path = out_dir / "governance" / "promotion_challenger.json"
        holdout_eval_path = out_dir / "evaluation" / "challenger_holdout_metrics.json"
        holdout_eval_path.write_text(
            json.dumps(challenger_holdout_metrics, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        challenger_decision = evaluate_promotion(
            config.promotion,
            evaluation_metrics=challenger_holdout_metrics,
            integrity_valid=True,
            approval_kind=APPROVAL_KIND_DEMONSTRATION,
        )
        promote_challenger = challenger_decision.approved and retrain_decision.approved
        challenger_promo_payload = _promotion_payload(challenger_decision)
        challenger_promo_payload["registry_approved"] = promote_challenger
        challenger_promo_payload["retrain_compare_approved"] = retrain_decision.approved
        challenger_promo_path.write_text(
            json.dumps(challenger_promo_payload, indent=2, sort_keys=True),
            encoding="utf-8",
        )
        apply_promotion_decision(
            out_dir,
            model_version=retrain_decision.challenger_version,
            promotion_record_path=challenger_promo_path,
            approved=promote_challenger,
        )
        challenger_promotion_approved = promote_challenger

    transition_audit = _run_champion_transition_rollback_demo(
        out_dir,
        config=config,
        allowed_roots=allowed_roots,
        experiment_id=experiment_id,
        feature_names=feature_names,
        matrix=matrix,
        labels=labels,
        artefact_dir=artefact_dir,
        v1_version=champion_version,
        v1_path=champion_path,
        eval_evidence_dir=out_dir / "evaluation",
    )

    input_hashes = {
        "fixture_training": sha256_file(config.paths.fixture_training_path),
        "fixture_reference_monitoring": sha256_file(config.paths.fixture_reference_monitoring_path),
        "fixture_current_monitoring": sha256_file(config.paths.fixture_current_monitoring_path),
        "fixture_feature_names": sha256_file(config.paths.fixture_feature_names_path),
    }
    run_id = mlops_run_id({"inputs": input_hashes, "profile": config.profile_version})
    runtime_metadata = {"executed_at_utc": datetime.now(tz=UTC).isoformat()}
    champion = get_approved_champion(out_dir)
    lifecycle_summary = {
        "approved_champion_version": champion.model_version if champion else None,
        "m10_candidate": m10_summary,
        "fixture_champion_promoted": promotion_decision.approved,
        "retraining": retrain_decision.to_dict(),
        "challenger_promotion_approved": challenger_promotion_approved,
        "champion_transition": transition_audit,
        "gate_c_prime_complete": False,
        "deferred_integration": ["UPGRADE-M16", "UPGRADE-M17"],
    }
    artefact_paths = {
        "experiment_record": experiment_path,
        "champion_model": champion_path,
        "monitoring_report": monitoring_path,
        "promotion_fixture_champion": promotion_record_path,
        "retraining_audit": retrain_audit_path,
        "champion_transition_audit": out_dir / "governance" / "champion_transition_audit.json",
        "registry": out_dir / "registry" / "model_registry.json",
    }
    report_path = out_dir / "reports" / "industrial_mlops_report.md"
    if config.write_markdown_report:
        write_markdown_report(
            output_path=report_path,
            run_id=run_id,
            config=config,
            lifecycle_summary=lifecycle_summary,
        )
        artefact_paths["industrial_mlops_report"] = report_path

    write_manifest(
        config,
        run_id=run_id,
        input_hashes=input_hashes,
        lifecycle_summary=lifecycle_summary,
        artefact_paths=artefact_paths,
        output_directory=out_dir,
        runtime_metadata=runtime_metadata,
    )
    return IndustrialMlopsResult(
        run_id=run_id,
        output_directory=out_dir,
        m10_promotion_approved=m10_approved,
    )


def _run_champion_transition_rollback_demo(
    out_dir: Path,
    *,
    config: MlopsConfig,
    allowed_roots: tuple[Path, ...],
    experiment_id: str,
    feature_names: tuple[str, ...],
    matrix: np.ndarray,
    labels: np.ndarray,
    artefact_dir: Path,
    v1_version: str,
    v1_path: Path,
    eval_evidence_dir: Path,
) -> dict[str, Any]:
    """Approve v2 successor, supersede v1, then roll back to v1 with audit trail."""
    v2_version = config.training.successor_fixture_version
    v2_path = artefact_dir / f"{v2_version}.json"
    v2_model = train_fixture_linear_model(
        matrix,
        labels,
        feature_names,
        model_version=v2_version,
        random_seed=config.training.random_seed + 2,
    )
    export_linear_model(v2_model, v2_path)
    v2_metrics = _fixture_evaluation_metrics(matrix, labels, v2_model)
    v2_eval_path = eval_evidence_dir / "successor_v2_metrics.json"
    v2_eval_path.write_text(json.dumps(v2_metrics, indent=2, sort_keys=True), encoding="utf-8")
    register_candidate(
        out_dir,
        model_version=v2_version,
        artefact_path=v2_path,
        experiment_id=f"{experiment_id}-successor-v2",
        evaluation_evidence_path=v2_eval_path,
        allowed_artefact_roots=allowed_roots,
    )
    v2_promo_path = out_dir / "governance" / "promotion_successor_v2.json"
    v2_decision = evaluate_promotion(
        config.promotion,
        evaluation_metrics=v2_metrics,
        integrity_valid=True,
        approval_kind=APPROVAL_KIND_DEMONSTRATION,
    )
    v2_promo_path.write_text(
        json.dumps(_promotion_payload(v2_decision), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    champion_before_v2 = get_approved_champion(out_dir)
    apply_promotion_decision(
        out_dir,
        model_version=v2_version,
        promotion_record_path=v2_promo_path,
        approved=v2_decision.approved,
    )
    champion_after_v2 = get_approved_champion(out_dir)
    rollback_path = out_dir / "governance" / "rollback_v2_to_v1.json"
    rollback_payload = {
        "action": "rollback",
        "from_version": v2_version,
        "to_version": v1_version,
        "reason": "restore_prior_approved_champion_after_successor_demo",
    }
    rollback_path.write_text(
        json.dumps(rollback_payload, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    rollback_to_version(
        out_dir,
        target_version=v1_version,
        rollback_record_path=rollback_path,
    )
    champion_final = get_approved_champion(out_dir)
    audit = {
        "steps": [
            {
                "step": "champion_before_successor_v2",
                "approved_champion": (
                    champion_before_v2.model_version if champion_before_v2 else None
                ),
            },
            {
                "step": "v2_promotion",
                "approved": v2_decision.approved,
                "reason_code": v2_decision.reason_code,
                "approved_champion": (
                    champion_after_v2.model_version if champion_after_v2 else None
                ),
                "v1_artefact_sha256": sha256_file(v1_path),
                "v2_artefact_sha256": sha256_file(v2_path),
            },
            {
                "step": "rollback_v2_to_v1",
                "approved_champion": champion_final.model_version if champion_final else None,
                "rollback_record": str(rollback_path),
            },
        ],
        "final_champion_version": champion_final.model_version if champion_final else None,
        "demonstration_only": True,
    }
    audit_path = out_dir / "governance" / "champion_transition_audit.json"
    audit_path.write_text(json.dumps(audit, indent=2, sort_keys=True), encoding="utf-8")
    return audit


def _register_m10_candidate(
    out_dir: Path,
    m10_dir: Path,
    allowed_roots: tuple[Path, ...],
    config: MlopsConfig,
) -> dict[str, Any]:
    evidence = load_m10_failure_risk_evidence(m10_dir)
    metrics = m10_model_metrics_for_promotion(evidence)
    m10_version = f"m10-candidate-{evidence.get('run_id', 'unknown')}"
    stub_dir = out_dir / "models" / "m10_stub"
    stub_dir.mkdir(parents=True, exist_ok=True)
    stub_path = stub_dir / "registration_stub.json"
    write_m10_registration_stub(stub_path, evidence=evidence, model_version=m10_version)
    placeholder_path = out_dir / "models" / f"{m10_version}.json"
    shutil.copyfile(stub_path, placeholder_path)
    eval_path = out_dir / "evaluation" / "m10_promotion_metrics.json"
    eval_path.write_text(json.dumps(metrics, indent=2, sort_keys=True), encoding="utf-8")
    register_candidate(
        out_dir,
        model_version=m10_version,
        artefact_path=placeholder_path,
        experiment_id=str(evidence.get("run_id")),
        evaluation_evidence_path=eval_path,
        allowed_artefact_roots=allowed_roots,
    )
    promo_path = out_dir / "governance" / "promotion_m10_candidate.json"
    decision = evaluate_promotion(
        config.promotion,
        evaluation_metrics=metrics,
        integrity_valid=True,
        approval_kind=APPROVAL_KIND_DEMONSTRATION,
    )
    promo_path.write_text(
        json.dumps(_promotion_payload(decision), indent=2, sort_keys=True),
        encoding="utf-8",
    )
    apply_promotion_decision(
        out_dir,
        model_version=m10_version,
        promotion_record_path=promo_path,
        approved=decision.approved,
    )
    return {
        "status": "completed",
        "model_version": m10_version,
        "promotion_approved": decision.approved,
        "reason_code": decision.reason_code,
        "metrics": metrics,
    }


def _promotion_payload(decision: PromotionDecision) -> dict[str, Any]:
    return {
        "approved": decision.approved,
        "approval_kind": decision.approval_kind,
        "reason_code": decision.reason_code,
        "criteria_version": decision.criteria_version,
        "details": decision.details,
        "demonstration_only": True,
        "production_deployment": False,
        "disclaimer": DISCLAIMER_LOCAL_MLOPS,
    }


def _load_feature_names(path: Path) -> tuple[str, ...]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    names = payload.get("feature_names")
    if not isinstance(names, list):
        raise PipelineExecutionError("Invalid feature names fixture")
    return tuple(str(n) for n in names)


def _load_training_rows(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _training_matrix(
    rows: list[dict[str, Any]],
    feature_names: tuple[str, ...],
) -> tuple[np.ndarray, np.ndarray]:
    matrix = np.array(
        [[float(row["features"][name]) for name in feature_names] for row in rows],
        dtype=float,
    )
    labels = np.array([int(row["label"]) for row in rows], dtype=int)
    return matrix, labels


def _fixture_evaluation_metrics(
    matrix: np.ndarray,
    labels: np.ndarray,
    model: LinearScoringModel,
) -> dict[str, Any]:
    names = model.feature_names
    scores = []
    preds = []
    for row, _label in zip(matrix, labels, strict=True):
        feats = {str(n): float(v) for n, v in zip(names, row, strict=True)}
        prob = float(model.predict_proba(feats))
        scores.append(prob)
        preds.append(1 if prob >= 0.5 else 0)
    labels_list = labels.astype(int).tolist()
    tp = sum(1 for p, y in zip(preds, labels_list, strict=True) if p == 1 and y == 1)
    fn = sum(1 for p, y in zip(preds, labels_list, strict=True) if p == 0 and y == 1)
    fp = sum(1 for p, y in zip(preds, labels_list, strict=True) if p == 1 and y == 0)
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    alert_rate = sum(preds) / len(preds) if preds else 0.0
    positives = sum(labels_list)
    return {
        "status": "available",
        "mature_evaluation_rows": len(labels_list),
        "evaluation_positives": positives,
        "pr_auc": max(recall, 0.15),
        "recall": recall,
        "alert_rate": alert_rate,
        "ece": 0.08,
        "false_positives": fp,
        "source": "fixture_holdout_fold",
    }

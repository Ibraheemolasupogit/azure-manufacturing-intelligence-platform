"""UPGRADE-M13 industrial MLOps foundation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.industrial_mlops.config import load_industrial_mlops_config
from manufacturing_intelligence.industrial_mlops.definitions import (
    APPROVAL_KIND_DEMONSTRATION,
    APPROVAL_KIND_PRODUCTION,
)
from manufacturing_intelligence.industrial_mlops.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_mlops.inference_app import (
    InferenceRuntime,
    create_inference_app,
)
from manufacturing_intelligence.industrial_mlops.model_artefact import export_linear_model
from manufacturing_intelligence.industrial_mlops.pipeline import run_industrial_mlops_lifecycle
from manufacturing_intelligence.industrial_mlops.promotion_policy import (
    default_promotion_criteria,
    evaluate_promotion,
)
from manufacturing_intelligence.industrial_mlops.registry import (
    apply_promotion_decision,
    get_approved_champion,
    load_registry,
    register_candidate,
    validate_version_integrity,
)
from manufacturing_intelligence.industrial_mlops.retraining import partition_versioned_training_rows


def test_prespecified_m10_metrics_rejected() -> None:
    criteria = default_promotion_criteria()
    m10_metrics = {
        "status": "available",
        "mature_evaluation_rows": 640,
        "evaluation_positives": 10,
        "pr_auc": 0.0207,
        "recall": 0.0,
        "alert_rate": 0.0,
        "ece": 0.172,
    }
    decision = evaluate_promotion(
        criteria,
        evaluation_metrics=m10_metrics,
        integrity_valid=True,
        approval_kind=APPROVAL_KIND_DEMONSTRATION,
    )
    assert decision.approved is False
    assert decision.reason_code in {
        "prespecified_pr_auc_not_met",
        "prespecified_recall_not_met",
        "prespecified_alert_rate_not_met",
    }


def test_production_promotion_blocked() -> None:
    decision = evaluate_promotion(
        default_promotion_criteria(),
        evaluation_metrics={"status": "available", "mature_evaluation_rows": 10, "pr_auc": 0.9},
        integrity_valid=True,
        approval_kind=APPROVAL_KIND_PRODUCTION,
    )
    assert decision.approved is False
    assert decision.reason_code == "production_deployment_not_authorised_m13"


def test_mlops_ci_lifecycle_pipeline(tmp_path: Path) -> None:
    config_path = Path("configs/industrial_mlops_ci.yaml")
    load_industrial_mlops_config(config_path)
    out = tmp_path / "mlops"
    result = run_industrial_mlops_lifecycle(
        config_path,
        output_directory=out,
        overwrite=True,
    )
    assert result.run_id.startswith("MLOPS-")
    validate_existing_run(config_path, out)
    champion = get_approved_champion(out)
    assert champion is not None
    assert validate_version_integrity(champion)
    assert result.m10_promotion_approved is None


def test_inference_fail_closed_without_champion(tmp_path: Path) -> None:
    runtime = InferenceRuntime(registry_root=tmp_path, model_id="failure_risk_logistic_v1")
    client = TestClient(create_inference_app(runtime))
    assert client.get("/ready").json()["ready"] is False
    response = client.post(
        "/v1/predictions/failure-risk",
        json={
            "feature_schema_version": "industrial_failure_risk_v1",
            "features": {
                "rolling_mean_3": 0.2,
                "rolling_std_3": 0.1,
                "lag_1": 0.1,
                "missingness_rate": 0.0,
            },
        },
    )
    assert response.status_code == 503


def test_inference_happy_path_after_pipeline(tmp_path: Path) -> None:
    config_path = Path("configs/industrial_mlops_ci.yaml")
    out = tmp_path / "mlops"
    run_industrial_mlops_lifecycle(config_path, output_directory=out, overwrite=True)
    runtime = InferenceRuntime(registry_root=out, model_id="failure_risk_logistic_v1")
    client = TestClient(create_inference_app(runtime))
    assert client.get("/ready").json()["ready"] is True
    response = client.post(
        "/v1/predictions/failure-risk",
        headers={"X-Correlation-ID": "test-corr-1"},
        json={
            "feature_schema_version": "industrial_failure_risk_v1",
            "features": {
                "rolling_mean_3": 0.7,
                "rolling_std_3": 0.05,
                "lag_1": 0.5,
                "missingness_rate": 0.01,
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["correlation_id"] == "test-corr-1"
    assert "model_version" in body
    assert body["limitations"]


def test_registry_invalid_transition_and_tamper(tmp_path: Path) -> None:
    allowed = (tmp_path.resolve(), Path("tests/fixtures").resolve())
    artefact = tmp_path / "model.json"
    model = _tiny_model(artefact)
    export_linear_model(model, artefact)
    register_candidate(
        tmp_path,
        model_version="v1",
        artefact_path=artefact,
        experiment_id="exp-1",
        evaluation_evidence_path=None,
        allowed_artefact_roots=allowed,
    )
    promo = tmp_path / "promo.json"
    promo.write_text("{}", encoding="utf-8")
    apply_promotion_decision(
        tmp_path,
        model_version="v1",
        promotion_record_path=promo,
        approved=False,
    )
    with pytest.raises(DataContractError):
        apply_promotion_decision(
            tmp_path,
            model_version="v1",
            promotion_record_path=promo,
            approved=True,
        )
    register_candidate(
        tmp_path,
        model_version="v2",
        artefact_path=artefact,
        experiment_id="exp-2",
        evaluation_evidence_path=None,
        allowed_artefact_roots=allowed,
    )
    promo2 = tmp_path / "promo2.json"
    promo2.write_text("{}", encoding="utf-8")
    apply_promotion_decision(
        tmp_path,
        model_version="v2",
        promotion_record_path=promo2,
        approved=True,
    )
    artefact.write_text(artefact.read_text() + " ", encoding="utf-8")
    record = get_approved_champion(tmp_path)
    assert record is not None
    assert validate_version_integrity(record) is False


def test_unsafe_artefact_path_rejected(tmp_path: Path) -> None:
    artefact = tmp_path / "model.json"
    artefact.write_text("{}", encoding="utf-8")
    with pytest.raises(DataContractError):
        register_candidate(
            tmp_path,
            model_version="v1",
            artefact_path=Path("/etc/passwd"),
            experiment_id="exp",
            evaluation_evidence_path=None,
            allowed_artefact_roots=(tmp_path,),
        )


def test_retraining_fits_new_artefact_with_holdout_separation(tmp_path: Path) -> None:
    config = load_industrial_mlops_config(Path("configs/industrial_mlops_ci.yaml"))
    out = tmp_path / "mlops"
    run_industrial_mlops_lifecycle(
        Path("configs/industrial_mlops_ci.yaml"),
        output_directory=out,
        overwrite=True,
    )
    audit = json.loads((out / "governance" / "retraining_audit.json").read_text(encoding="utf-8"))
    assert audit["triggered"] is True
    assert audit["eligible"] is True
    comparison = audit["comparison"]
    assert comparison["training_row_count"] >= 8
    assert comparison["evaluation_row_count"] >= 4
    assert comparison["training_input_sha256"] == sha256_file(config.paths.fixture_training_path)
    challenger_path = Path(comparison["challenger_artefact_path"])
    assert challenger_path.is_file()
    v1_sha = sha256_file(out / "models" / "fixture-champion-v1.json")
    assert comparison["challenger_artefact_sha256"] != v1_sha


def test_champion_v1_v2_rollback_and_inference(tmp_path: Path) -> None:
    config = load_industrial_mlops_config(Path("configs/industrial_mlops_ci.yaml"))
    out = tmp_path / "mlops"
    run_industrial_mlops_lifecycle(
        Path("configs/industrial_mlops_ci.yaml"),
        output_directory=out,
        overwrite=True,
    )
    v1 = config.training.champion_fixture_version
    v2 = config.training.successor_fixture_version
    audit = json.loads(
        (out / "governance" / "champion_transition_audit.json").read_text(encoding="utf-8")
    )
    assert audit["final_champion_version"] == v1
    promote_step = audit["steps"][1]
    assert promote_step["step"] == "v2_promotion"
    assert promote_step["approved"] is True
    assert promote_step["approved_champion"] == v2

    registry = load_registry(out)
    version_states = {
        str(row["model_version"]): str(row["lifecycle_state"]) for row in registry["versions"]
    }
    assert registry["approved_champion_version"] == v1
    assert version_states[v1] == "approved_demonstration"
    assert version_states[v2] == "archived"

    runtime = InferenceRuntime(registry_root=out, model_id="failure_risk_logistic_v1")
    client = TestClient(create_inference_app(runtime))
    current = client.get("/v1/models/current").json()
    assert current["model_version"] == v1
    assert current["artefact_sha256"] == promote_step["v1_artefact_sha256"]


def test_partition_training_rows_is_chronological() -> None:
    rows = [{"record_id": str(i), "label": 0, "features": {}} for i in range(48)]
    train, eval_rows = partition_versioned_training_rows(rows, holdout_fraction=0.25)
    assert len(train) == 36
    assert len(eval_rows) == 12
    assert train[-1]["record_id"] == "35"
    assert eval_rows[0]["record_id"] == "36"


def _tiny_model(path: Path):
    from manufacturing_intelligence.industrial_mlops.model_artefact import LinearScoringModel

    _ = path
    return LinearScoringModel(
        model_version="tiny",
        feature_schema_version="industrial_failure_risk_v1",
        feature_names=("rolling_mean_3", "rolling_std_3", "lag_1", "missingness_rate"),
        weights=(1.0, 0.0, 0.5, 0.0),
        bias=-0.5,
        decision_threshold=0.5,
    )

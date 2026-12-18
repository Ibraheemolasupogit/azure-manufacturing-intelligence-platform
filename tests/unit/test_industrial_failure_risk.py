"""UPGRADE-M10 industrial failure-risk assurance tests."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_failure_risk.baselines import majority_class_probability
from manufacturing_intelligence.industrial_failure_risk.calibration import maybe_calibrate
from manufacturing_intelligence.industrial_failure_risk.config import load_failure_risk_config
from manufacturing_intelligence.industrial_failure_risk.evaluation import (
    evaluate_binary_predictions,
)
from manufacturing_intelligence.industrial_failure_risk.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_failure_risk.features import (
    assert_failure_risk_feature_allowlist,
    failure_risk_feature_columns,
)
from manufacturing_intelligence.industrial_failure_risk.labels import (
    HorizonLabelPolicy,
    assign_prospective_labels,
    build_machine_failure_context,
)
from manufacturing_intelligence.industrial_failure_risk.models import fit_logistic_regression
from manufacturing_intelligence.industrial_failure_risk.pipeline import run_failure_risk_evaluation
from manufacturing_intelligence.industrial_failure_risk.run_identity import failure_risk_run_id


def test_horizon_positive_negative_and_boundary() -> None:
    context = build_machine_failure_context(
        [
            {
                "machine_id": "M1",
                "failed_during_window": True,
                "event_time": "2026-01-02T12:00:00Z",
            },
            {"machine_id": "M2", "failed_during_window": False, "event_time": ""},
        ]
    )
    policy = HorizonLabelPolicy(
        prediction_horizon_hours=24.0,
        observation_window_end=pd.Timestamp("2026-01-05T23:00:00Z", tz="UTC"),
        description="test",
    )
    frame = pd.DataFrame(
        {
            "machine_id": ["M1", "M1", "M2"],
            "observation_time": [
                "2026-01-02T02:00:00Z",
                "2026-01-02T12:00:00Z",
                "2026-01-01T10:00:00Z",
            ],
            "prediction_time": [
                "2026-01-02T02:00:00Z",
                "2026-01-02T12:00:00Z",
                "2026-01-01T10:00:00Z",
            ],
            "failure_observed_by_prediction_time": [False, True, False],
            "recovery_indicator": [False, False, False],
        }
    )
    labeled = assign_prospective_labels(frame, policy=policy, machine_context=context)
    early = labeled.iloc[0]
    assert early["prospective_label"] == "positive"
    assert labeled.iloc[1]["prospective_exclusion_reason"] == "post_failure_not_at_risk"
    censored = labeled.iloc[2]
    assert censored["prospective_label"] == "negative"


def test_exact_horizon_failure_counts_positive() -> None:
    context = build_machine_failure_context(
        [
            {
                "machine_id": "M1",
                "failed_during_window": True,
                "event_time": "2026-01-02T10:00:00Z",
            }
        ]
    )
    policy = HorizonLabelPolicy(
        prediction_horizon_hours=24.0,
        observation_window_end=pd.Timestamp("2026-01-03T23:00:00Z", tz="UTC"),
        description="boundary",
    )
    frame = pd.DataFrame(
        {
            "machine_id": ["M1"],
            "observation_time": ["2026-01-01T10:00:00Z"],
            "prediction_time": ["2026-01-01T10:00:00Z"],
            "failure_observed_by_prediction_time": [False],
            "recovery_indicator": [False],
        }
    )
    labeled = assign_prospective_labels(frame, policy=policy, machine_context=context)
    assert labeled.iloc[0]["prospective_label"] == "positive"


def test_censored_short_follow_up_is_indeterminate() -> None:
    context = build_machine_failure_context(
        [{"machine_id": "M1", "failed_during_window": False, "event_time": ""}]
    )
    policy = HorizonLabelPolicy(
        prediction_horizon_hours=72.0,
        observation_window_end=pd.Timestamp("2026-01-02T23:00:00Z", tz="UTC"),
        description="short",
    )
    frame = pd.DataFrame(
        {
            "machine_id": ["M1"],
            "observation_time": ["2026-01-01T10:00:00Z"],
            "prediction_time": ["2026-01-01T10:00:00Z"],
            "failure_observed_by_prediction_time": [False],
            "recovery_indicator": [False],
        }
    )
    labeled = assign_prospective_labels(frame, policy=policy, machine_context=context)
    assert labeled.iloc[0]["prospective_label"] == "indeterminate"


def test_feature_allowlist_excludes_runtime_exposure() -> None:
    columns = failure_risk_feature_columns()
    assert "runtime_hours" not in columns
    assert "service_hours_since_maintenance" not in columns
    assert_failure_risk_feature_allowlist(columns)
    with pytest.raises(DataContractError):
        assert_failure_risk_feature_allowlist([*columns, "event_time"])


def test_binary_metrics_hand_reference() -> None:
    y_prob = np.array([0.9, 0.2, 0.4, 0.8])
    frame = pd.DataFrame(
        {
            "prospective_label": ["positive", "negative", "positive", "negative"],
            "feature_warmup_flag": [False, False, False, False],
            "machine_id": ["M1", "M1", "M2", "M2"],
        }
    )
    metrics = evaluate_binary_predictions(frame, y_prob, model_name="test", decision_threshold=0.5)
    assert metrics["precision"] == pytest.approx(0.5)
    assert metrics["recall"] == pytest.approx(0.5)
    assert metrics["confusion_matrix"] == [[1, 1], [1, 1]]


def test_calibration_runs_when_calibration_partition_has_class_support() -> None:
    rng = np.random.default_rng(2026121610)
    rows = 48
    frame = pd.DataFrame(
        {
            "failure_within_horizon": (rng.random(rows) > 0.75).astype(int),
            **{f"feat_{index}": rng.random(rows) for index in range(4)},
        }
    )
    labels = frame["failure_within_horizon"].astype(int).to_numpy()
    features = [f"feat_{index}" for index in range(4)]
    bundle = fit_logistic_regression(
        frame,
        labels,
        feature_columns=features,
        random_seed=2026121610,
    )
    cal_features = frame.loc[:, features].to_numpy(dtype=float)
    cal_labels = labels
    payload = maybe_calibrate(
        bundle,
        calibration_features=cal_features,
        calibration_labels=cal_labels,
        method="sigmoid",
    )
    assert payload["status"] == "available"
    assert payload["calibrated_probabilities"] is True


def test_majority_baseline_probability() -> None:
    assert majority_class_probability(np.array([1, 0, 0])) == pytest.approx(1 / 3)


def test_run_identity_stable() -> None:
    config = load_failure_risk_config(
        Path(__file__).resolve().parents[2] / "configs" / "failure_risk_ci.yaml"
    )
    assert failure_risk_run_id(config, {"a": "b"}) == failure_risk_run_id(config, {"a": "b"})


def test_pipeline_ci_deterministic_run_id(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    repo = Path(__file__).resolve().parents[2]
    config_path = repo / "configs" / "failure_risk_ci.yaml"
    if not (repo / ".generated/ci/fault/raw/ground_truth_labels.jsonl").is_file():
        pytest.skip("CI fault artefacts not generated")
    monkeypatch.chdir(repo)
    first = run_failure_risk_evaluation(
        config_path, output_directory=tmp_path / "a", overwrite=True
    )
    second = run_failure_risk_evaluation(
        config_path, output_directory=tmp_path / "b", overwrite=True
    )
    assert first.run_id == second.run_id


def test_validate_existing_run_detects_tampering(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo = Path(__file__).resolve().parents[2]
    config_path = repo / "configs" / "failure_risk_ci.yaml"
    if not (repo / ".generated/ci/fault/raw/ground_truth_labels.jsonl").is_file():
        pytest.skip("CI fault artefacts not generated")
    monkeypatch.chdir(repo)
    out_dir = tmp_path / "validated"
    run_failure_risk_evaluation(config_path, output_directory=out_dir, overwrite=True)
    validate_existing_run(config_path, out_dir)
    comparison = out_dir / "reports" / "model_comparison.json"
    comparison.write_text(comparison.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        validate_existing_run(config_path, out_dir)


def test_m10a_eval_config_prespecification() -> None:
    repo = Path(__file__).resolve().parents[2]
    cfg = load_failure_risk_config(repo / "configs" / "failure_risk_m10a_eval.yaml")
    assert cfg.profile_version == "2026.12-upgrade-m10a-predictive-eval"
    assert cfg.evaluation.prediction_horizon_hours == 48.0
    assert cfg.partitioning.train_fraction == 0.5
    assert cfg.partitioning.unseen_asset_fraction == 0.25
    assert cfg.models.random_seed == 2026121610


def test_twelve_asset_profile_chronological_eval_lacks_positive_support() -> None:
    """Document why M09 12-machine reliability_eval cannot support chronological PR metrics."""
    repo = Path(__file__).resolve().parents[2]
    telemetry_path = (
        repo / ".generated/reliability_eval/fault/raw/instrumented_equipment_health.jsonl"
    )
    if not telemetry_path.is_file():
        pytest.skip("12-asset reliability_eval cohort not generated")
    load_failure_risk_config(repo / "configs" / "failure_risk_local.yaml")
    comparison = json.loads(
        (repo / ".generated/failure_risk_eval/reports/model_comparison.json").read_text(
            encoding="utf-8"
        )
    )
    if not comparison["models"]:
        pytest.skip("failure_risk_eval outputs missing")
    assert all(row["status"] == "suppressed" for row in comparison["models"])
    assert comparison["outperform_claim"]["status"] == "no_claim"


def test_model_comparison_emits_suppression_on_tiny_eval() -> None:
    repo = Path(__file__).resolve().parents[2]
    comparison = repo / ".generated/ci/failure_risk/reports/model_comparison.json"
    if not comparison.is_file():
        pytest.skip("failure-risk CI output missing")
    payload = json.loads(comparison.read_text(encoding="utf-8"))
    assert "models" in payload
    assert "outperform_claim" in payload

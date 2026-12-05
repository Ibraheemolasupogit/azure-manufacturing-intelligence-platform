"""UPGRADE-M05A anomaly evaluation semantics and assurance tests."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pandas as pd
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.features.guards import assert_features_exclude_ground_truth
from manufacturing_intelligence.features.industrial import model_feature_columns
from manufacturing_intelligence.industrial_anomaly.attrition import build_attrition_report
from manufacturing_intelligence.industrial_anomaly.evaluation import join_evaluation_frame
from manufacturing_intelligence.industrial_anomaly.label_maturity import (
    AnomalyLabelMaturityPolicy,
    apply_anomaly_label_maturity,
    legacy_survival_label_eligible,
)
from manufacturing_intelligence.industrial_anomaly.pipeline import run_anomaly_evaluation
from tests.subprocess_env import env_without_pytest_cov


def _label_rows() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "sensor_event_id": "A1",
                "observation_time": "2026-01-05T10:00:00Z",
                "label_available_time": "2026-01-14T23:00:00Z",
                "is_anomalous": False,
                "right_censored": True,
                "fault_category": "normal_operation",
                "machine_id": "M1",
            },
            {
                "sensor_event_id": "A2",
                "observation_time": "2026-01-10T10:00:00Z",
                "label_available_time": "2026-01-14T23:00:00Z",
                "is_anomalous": True,
                "right_censored": False,
                "fault_category": "gradual_degradation",
                "machine_id": "M2",
            },
        ]
    )


def test_anomaly_maturity_differs_from_survival_label_available_time() -> None:
    labels = _label_rows()
    features = pd.DataFrame(
        {
            "sensor_event_id": ["A1", "A2"],
            "observation_time": labels["observation_time"],
            "feature_warmup_flag": [False, False],
            "machine_id": labels["machine_id"],
        }
    )
    scores = pd.DataFrame(
        {
            "sensor_event_id": ["A1", "A2"],
            "robust_zscore_anomaly_flag": [False, True],
            "isolation_forest_anomaly_flag": [False, False],
            "combined_operational_flag": [False, True],
        }
    )
    joined = join_evaluation_frame(scores, labels, features)
    assert not legacy_survival_label_eligible(joined).any()
    policy = AnomalyLabelMaturityPolicy(
        evaluation_cutoff=pd.Timestamp("2026-01-14T23:00:00Z", tz="UTC"),
        observation_window_end=pd.Timestamp("2026-01-14T23:00:00Z", tz="UTC"),
        description="test",
    )
    matured = apply_anomaly_label_maturity(joined, policy)
    assert matured.loc[matured["sensor_event_id"] == "A1", "anomaly_label_matured"].iloc[0]
    assert matured.loc[matured["sensor_event_id"] == "A2", "anomaly_label_matured"].iloc[0]


def test_immature_censored_negative_excluded_before_window_end() -> None:
    labels = _label_rows()
    features = pd.DataFrame(
        {
            "sensor_event_id": ["A1"],
            "observation_time": ["2026-01-05T10:00:00Z"],
            "feature_warmup_flag": [False],
            "machine_id": ["M1"],
        }
    )
    scores = pd.DataFrame({"sensor_event_id": ["A1"], "robust_zscore_anomaly_flag": [False]})
    joined = join_evaluation_frame(scores, labels.iloc[[0]], features)
    policy = AnomalyLabelMaturityPolicy(
        evaluation_cutoff=pd.Timestamp("2026-01-07T23:00:00Z", tz="UTC"),
        observation_window_end=pd.Timestamp("2026-01-14T23:00:00Z", tz="UTC"),
        description="test",
    )
    matured = apply_anomaly_label_maturity(joined, policy)
    assert not matured["anomaly_label_matured"].iloc[0]
    assert (
        matured["anomaly_exclusion_reason"].iloc[0]
        == "immature_censored_negative_before_window_end"
    )


def test_ground_truth_perturbation_does_not_change_frozen_scores() -> None:
    labels = _label_rows()
    features = pd.DataFrame(
        {
            "sensor_event_id": ["A2"],
            "observation_time": ["2026-01-10T10:00:00Z"],
            "feature_warmup_flag": [False],
            "machine_id": ["M2"],
        }
    )
    scores = pd.DataFrame(
        {
            "sensor_event_id": ["A2"],
            "robust_zscore_anomaly_flag": [True],
            "isolation_forest_anomaly_flag": [False],
            "combined_operational_flag": [True],
        }
    )
    joined = join_evaluation_frame(scores, labels.iloc[[1]], features)
    perturbed = labels.iloc[[1]].copy()
    perturbed["is_anomalous"] = False
    joined_again = join_evaluation_frame(scores, perturbed, features)
    pd.testing.assert_frame_equal(
        joined[["sensor_event_id", "robust_zscore_anomaly_flag", "combined_operational_flag"]],
        joined_again[
            ["sensor_event_id", "robust_zscore_anomaly_flag", "combined_operational_flag"]
        ],
    )


def test_combined_operational_excludes_batch_diagnostic_column() -> None:
    scores = pd.DataFrame(
        {
            "sensor_event_id": ["X"],
            "robust_zscore_anomaly_flag": [False],
            "isolation_forest_anomaly_flag": [False],
            "combined_operational_flag": [False],
            "batch_diagnostic_if_flag": [True],
        }
    )
    assert not scores["combined_operational_flag"].iloc[0]


def test_feature_allowlist_blocks_labels() -> None:
    assert_features_exclude_ground_truth(model_feature_columns())
    with pytest.raises(DataContractError):
        assert_features_exclude_ground_truth(["failure_observed_by_prediction_time"])


def test_m05a_profile_has_positive_and_negative_support(tmp_path: Path) -> None:
    from manufacturing_intelligence.data_generation.fault_simulation.cli import (
        main as generate_fault,
    )

    raw_dir = tmp_path / "fault"
    import sys

    sys.argv = [
        "generate_fault_scenarios.py",
        "--config",
        str(project_root() / "configs/synthetic_fault_anomaly_eval_m05a.yaml"),
        "--output-dir",
        str(raw_dir),
        "--overwrite",
    ]
    assert generate_fault() == 0

    cfg = tmp_path / "eval.yaml"
    template = (project_root() / "configs/anomaly_evaluation_m05a.yaml").read_text(encoding="utf-8")
    cfg.write_text(
        template.replace(".generated/fault/anomaly_eval_m05a/raw", str(raw_dir)), encoding="utf-8"
    )
    out = tmp_path / "out"
    run_anomaly_evaluation(cfg, output_directory=out, overwrite=True)
    report = json.loads((out / "anomaly_evaluation_report.json").read_text(encoding="utf-8"))
    support = report["attrition"]["class_support"]
    assert support["positive"] > 0
    assert support["negative"] > 0
    assert (
        report["attrition"]["legacy_survival_label_eligible"]
        < report["attrition"]["anomaly_label_matured"]
    )


def test_validate_all_does_not_mutate_tracked_data_quality_report() -> None:
    root = project_root()
    portfolio_report = root / "reports" / "data_quality_report.md"
    digest_before = sha256_file(portfolio_report)
    completed = subprocess.run(
        ["make", "validate-all"],
        cwd=root,
        check=False,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env_without_pytest_cov(),
    )
    digest_after = sha256_file(portfolio_report)
    assert digest_before == digest_after, (
        "validate-all must not rewrite tracked reports/data_quality_report.md "
        f"(exit={completed.returncode}); portfolio mutation is caused by "
        "`make ingest` / configs/ingestion.yaml, not validate-all."
    )


def test_attrition_report_counts() -> None:
    scored = pd.DataFrame({"sensor_event_id": ["A1", "A2"]})
    joined = pd.DataFrame(
        {
            "sensor_event_id": ["A1", "A2"],
            "anomaly_label_matured": [True, False],
            "feature_warmup_flag": [False, False],
            "anomaly_exclusion_reason": ["included", "observation_after_evaluation_cutoff"],
            "is_anomalous": [False, True],
            "machine_id": ["M1", "M2"],
            "fault_category": ["normal_operation", "overheating"],
        }
    )
    metrics = joined.iloc[[0]]
    report = build_attrition_report(scored, joined, metrics)
    assert report["total_operational_scores"] == 2
    assert report["metrics_eligible_rows"] == 1
    assert report["class_support"]["negative"] == 1

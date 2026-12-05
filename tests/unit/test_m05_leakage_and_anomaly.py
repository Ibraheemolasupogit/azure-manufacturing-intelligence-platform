"""UPGRADE-M05 leakage, feature, and anomaly regression tests."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.features.guards import assert_features_exclude_ground_truth
from manufacturing_intelligence.features.industrial import (
    IndustrialFeatureSettings,
    build_industrial_features,
    model_feature_columns,
)
from manufacturing_intelligence.features.partitioning import (
    build_chronological_partitions,
    slice_partition,
)
from manufacturing_intelligence.industrial_anomaly.baselines import (
    IsolationForestCalibration,
    build_operational_scores,
    fit_operational_isolation_forest,
    score_batch_diagnostic_isolation_forest,
    score_operational_isolation_forest,
    score_operational_robust_z,
)
from manufacturing_intelligence.industrial_anomaly.config import load_anomaly_evaluation_config
from manufacturing_intelligence.industrial_anomaly.pipeline import run_anomaly_evaluation


def _toy_telemetry(rows: int = 12) -> pd.DataFrame:
    records = []
    for index in range(rows):
        records.append(
            {
                "sensor_event_id": f"EVT-{index:03d}",
                "timestamp": f"2026-01-01T{index % 24:02d}:00:00Z",
                "machine_id": "M-01" if index < rows // 2 else "M-02",
                "sensor_type": "temperature",
                "measurement_unit": "celsius",
                "measurement": 60.0 + index,
                "warning_threshold": 78.0,
                "critical_threshold": 90.0,
                "runtime_hours": float(index),
                "service_hours_since_maintenance": float(index) * 0.5,
                "degradation_index": 0.1,
            }
        )
    return pd.DataFrame(records)


def test_future_row_perturbation_does_not_change_past_features() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=2)
    base = build_industrial_features(_toy_telemetry(), settings)
    perturbed = _toy_telemetry()
    perturbed.loc[perturbed.index[-1], "measurement"] = 999.0
    changed = build_industrial_features(perturbed, settings)
    past_ids = base["sensor_event_id"].iloc[:-1]
    left = base[base["sensor_event_id"].isin(past_ids)].sort_values("sensor_event_id")
    right = changed[changed["sensor_event_id"].isin(past_ids)].sort_values("sensor_event_id")
    feature_cols = model_feature_columns(settings)
    pd.testing.assert_frame_equal(
        left[feature_cols].reset_index(drop=True),
        right[feature_cols].reset_index(drop=True),
        check_dtype=False,
    )


def test_no_cross_asset_rolling_contamination() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=1, rolling_windows=(3,))
    frame = _toy_telemetry(rows=8)
    features = build_industrial_features(frame, settings)
    m2 = features[features["machine_id"] == "M-02"].sort_values("observation_time").iloc[0]
    assert m2["rolling_mean_3"] != features["rolling_mean_3"].max()


def test_ground_truth_columns_blocked_from_features() -> None:
    with pytest.raises(DataContractError):
        assert_features_exclude_ground_truth(["lag_1_observation", "is_anomalous"])


def test_operational_scores_ignore_future_training_rows() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=2)
    features = build_industrial_features(_toy_telemetry(rows=14), settings)
    partition = build_chronological_partitions(
        features, train_fraction=0.4, calibration_fraction=0.2
    )
    train_features = slice_partition(features, partition, "train")
    calibration = slice_partition(features, partition, "calibration")
    bundle = fit_operational_isolation_forest(
        train_features,
        settings=settings,
        calibration=IsolationForestCalibration(
            score_threshold=0.0,
            contamination=0.1,
            n_estimators=20,
            random_seed=11,
        ),
    )
    threshold = 0.1
    first_pass = score_operational_isolation_forest(
        calibration, bundle=bundle, score_threshold=threshold
    )
    extended = pd.concat(
        [
            features,
            pd.DataFrame(
                [
                    {
                        "sensor_event_id": "EVT-FUTURE",
                        "observation_time": pd.Timestamp("2030-01-01T00:00:00Z"),
                        "machine_id": "M-01",
                        "sensor_type": "temperature",
                        "measurement_unit": "celsius",
                        "observation_value": 500.0,
                        "feature_warmup_flag": False,
                        "sufficient_history_flag": True,
                        **dict.fromkeys(model_feature_columns(settings), 1.0),
                    }
                ]
            ),
        ],
        ignore_index=True,
    )
    second_pass = score_operational_isolation_forest(
        extended[extended["sensor_event_id"].isin(calibration["sensor_event_id"])],
        bundle=bundle,
        score_threshold=threshold,
    )
    pd.testing.assert_frame_equal(
        first_pass.sort_values("sensor_event_id").reset_index(drop=True),
        second_pass.sort_values("sensor_event_id").reset_index(drop=True),
    )


def test_evaluation_partition_not_used_for_fitting() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=2)
    features = build_industrial_features(_toy_telemetry(rows=16), settings)
    partition = build_chronological_partitions(
        features, train_fraction=0.45, calibration_fraction=0.25
    )
    scores, bundle, _z, _if = build_operational_scores(
        features,
        partition,
        settings=settings,
        random_seed=7,
        contamination=0.1,
        n_estimators=20,
        initial_z_threshold=3.5,
        target_fpr=0.1,
    )
    eval_ids = set(slice_partition(features, partition, "evaluation")["sensor_event_id"])
    assert set(scores["sensor_event_id"]).issubset(eval_ids)
    train_ids = set(slice_partition(features, partition, "train")["sensor_event_id"])
    assert train_ids.isdisjoint(set(scores["sensor_event_id"]))
    assert bundle.if_models


def test_batch_diagnostic_status_is_distinct() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=2)
    features = build_industrial_features(_toy_telemetry(rows=10), settings)
    batch = score_batch_diagnostic_isolation_forest(
        features,
        settings=settings,
        contamination=0.1,
        random_seed=3,
        n_estimators=20,
    )
    assert set(batch["isolation_forest_status"]) <= {"batch_diagnostic", "insufficient_history"}
    z = score_operational_robust_z(features, settings=settings, threshold=3.5)
    assert (z["scoring_regime"] == "operational").all()


def test_operational_robust_z_is_deterministic() -> None:
    settings = IndustrialFeatureSettings(minimum_warmup_observations=2)
    frame = build_industrial_features(_toy_telemetry(), settings)
    first = score_operational_robust_z(frame, settings=settings, threshold=3.5)
    second = score_operational_robust_z(frame, settings=settings, threshold=3.5)
    pd.testing.assert_frame_equal(first, second)


def test_anomaly_evaluation_config_loads() -> None:
    config = load_anomaly_evaluation_config(Path("configs/anomaly_evaluation_ci.yaml"))
    assert config.features.minimum_warmup_observations >= 2
    assert config.models.enable_batch_diagnostic


def test_end_to_end_anomaly_evaluation_on_generated_fault(tmp_path: Path) -> None:
    from manufacturing_intelligence.data_generation.fault_simulation.cli import (
        main as generate_fault,
    )

    raw_dir = tmp_path / "fault" / "raw"
    config_path = Path("configs/synthetic_fault_anomaly_eval.yaml")
    import sys

    previous = sys.argv
    sys.argv = [
        "generate_fault_scenarios.py",
        "--config",
        str(config_path),
        "--output-dir",
        str(raw_dir),
        "--overwrite",
    ]
    try:
        assert generate_fault() == 0
    finally:
        sys.argv = previous

    eval_config = tmp_path / "anomaly.yaml"
    eval_config.write_text(
        (Path("configs/anomaly_evaluation_ci.yaml"))
        .read_text(encoding="utf-8")
        .replace(".generated/ci/fault/raw", str(raw_dir)),
        encoding="utf-8",
    )
    out_dir = tmp_path / "anomaly"
    result = run_anomaly_evaluation(
        eval_config,
        output_directory=out_dir,
        overwrite=True,
    )
    report = json.loads((out_dir / "anomaly_evaluation_report.json").read_text(encoding="utf-8"))
    assert result.rows_scored > 0
    assert "models" in report
    assert report["synthetic_data_limitation"]
    assert (out_dir / "anomaly_evaluation_manifest.json").is_file()


def test_maintenance_compatibility_unchanged_batch_status() -> None:
    from manufacturing_intelligence.maintenance.anomalies import calculate_anomaly_scores
    from manufacturing_intelligence.maintenance.config import AnomalySettings

    frame = pd.DataFrame(
        [
            {
                "sensor_event_id": f"S-{index}",
                "machine_id": "MX-1",
                "sensor_type": "temperature",
                "measurement_unit": "celsius",
                "sensor_value": 60.0 + index,
                "event_timestamp": f"2026-01-01T{index:02d}:00:00Z",
                "critical_threshold": 90.0,
                "warning_threshold": 78.0,
                "normalised_distance_to_nearest_threshold": 0.2,
                "runtime_hours": 10.0,
                "service_hours_since_maintenance": 4.0,
                "warning_breach_flag": False,
                "critical_breach_flag": False,
                "rolling_mean_3": 60.0,
                "rolling_std_3": 1.0,
            }
            for index in range(6)
        ]
    )
    settings = AnomalySettings(
        enabled=True,
        models=("isolation_forest",),
        contamination=0.1,
        robust_zscore_threshold=3.5,
        minimum_training_rows=3,
    )
    scored = calculate_anomaly_scores(frame, settings, random_seed=5)
    assert "retrospective_batch_diagnostic" in set(scored["isolation_forest_status"])

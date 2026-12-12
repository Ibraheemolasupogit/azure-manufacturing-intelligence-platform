"""Focused tests for industrial EDA statistics."""

from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.industrial_eda.correlation import (
    pearson_spearman_pair_independent_units,
)
from manufacturing_intelligence.industrial_eda.descriptive import (
    numeric_summary,
    outlier_diagnostics,
)
from manufacturing_intelligence.industrial_eda.existing_run import validate_existing_run
from manufacturing_intelligence.industrial_eda.inferential import (
    adjust_p_values_bh,
    adjust_p_values_bonferroni,
    compare_two_groups,
    mean_confidence_interval,
    multiple_testing_summary,
)
from manufacturing_intelligence.industrial_eda.joins import validate_join_cardinality
from manufacturing_intelligence.industrial_eda.pipeline import run_industrial_eda
from manufacturing_intelligence.industrial_eda.sampling_units import (
    assess_measurement_comparability,
    compare_two_groups_independent_units,
    mean_confidence_interval_independent_units,
    suppressed_row_level_comparison,
)
from manufacturing_intelligence.industrial_eda.studies.cross_domain import run_cross_domain_study
from manufacturing_intelligence.industrial_eda.studies.equipment_telemetry import (
    run_equipment_telemetry_study,
)
from manufacturing_intelligence.industrial_eda.studies.manufacturing_quality import (
    run_manufacturing_quality_study,
)
from tests.subprocess_env import env_without_pytest_cov


def test_numeric_summary_reference_values() -> None:
    values = np.array([2.0, 4.0, 6.0, 8.0])
    summary = numeric_summary(values)
    assert summary.count == 4
    assert summary.mean == 5.0
    assert summary.median == 5.0
    assert summary.variance == pytest.approx(20 / 3)
    assert summary.std_dev == pytest.approx(math.sqrt(20 / 3))
    assert summary.iqr == pytest.approx(3.0)


def test_empty_and_constant_inputs() -> None:
    empty = numeric_summary(np.array([np.nan, np.inf]))
    assert empty.count == 0
    assert empty.mean is None
    constant = numeric_summary(np.array([3.0, 3.0, 3.0]))
    assert constant.variance == pytest.approx(0.0)
    outliers = outlier_diagnostics(np.array([1.0, 1.0]))
    assert outliers["outlier_count"] is None


def test_mean_confidence_interval_small_sample() -> None:
    result = mean_confidence_interval(np.array([1.0, 2.0]))
    assert result.point_estimate is None
    assert result.sample_size == 2


def test_compare_groups_and_effect_size() -> None:
    group_a = np.array([1.0, 2.0, 3.0, 4.0, 5.0])
    group_b = np.array([3.0, 4.0, 5.0, 6.0, 7.0])
    comparison = compare_two_groups(group_a, group_b, prefer_parametric=True)
    assert comparison.p_value is not None
    assert comparison.effect_size is not None


def test_multiple_testing_correction() -> None:
    adjusted_bh = adjust_p_values_bh([0.01, 0.04, 0.03])
    assert adjusted_bh[0] <= adjusted_bh[1]
    adjusted_bonf = adjust_p_values_bonferroni([0.01, 0.04])
    assert adjusted_bonf[0] == pytest.approx(0.02)
    summary = multiple_testing_summary(["h1", "h2"], [0.01, 0.5], method="benjamini_hochberg")
    assert len(summary["tests"]) == 2


def test_join_cardinality_invalid() -> None:
    left = pd.DataFrame({"batch_id": ["b1", "b1"], "value": [1, 2]})
    right = pd.DataFrame({"batch_id": ["b1", "b1"], "metric": [1, 2]})
    result = validate_join_cardinality(
        left,
        right,
        left_key="batch_id",
        right_key="batch_id",
        join_name="test_join",
        max_right_matches_per_left=1,
    )
    assert result["valid"] is False


def _write_minimal_fault_fixtures(directory: Path) -> tuple[Path, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    telemetry = directory / "instrumented_equipment_health.jsonl"
    labels = directory / "ground_truth_labels.jsonl"
    telemetry.write_text(
        "\n".join(
            [
                (
                    '{"sensor_event_id":"FH-T1","timestamp":"2026-01-01T02:00:00Z",'
                    '"plant_id":"PLANT-01","line_id":"LINE-01-01","machine_id":"MACH-01-01-01",'
                    '"sensor_id":"S1","sensor_type":"temperature","measurement":64.0,'
                    '"measurement_unit":"celsius","warning_threshold":78.0,'
                    '"critical_threshold":90.0,"threshold_status":"normal",'
                    '"runtime_hours":1.0,"service_hours_since_maintenance":1.0,'
                    '"degradation_index":0.1,"operating_mode":"production",'
                    '"maintenance_state":"none"}'
                ),
                (
                    '{"sensor_event_id":"FH-T2","timestamp":"2026-01-01T03:00:00Z",'
                    '"plant_id":"PLANT-01","line_id":"LINE-01-01","machine_id":"MACH-01-01-01",'
                    '"sensor_id":"S1","sensor_type":"temperature","measurement":88.0,'
                    '"measurement_unit":"celsius","warning_threshold":78.0,'
                    '"critical_threshold":90.0,"threshold_status":"critical",'
                    '"runtime_hours":2.0,"service_hours_since_maintenance":1.0,'
                    '"degradation_index":0.9,"operating_mode":"production",'
                    '"maintenance_state":"none"}'
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    labels.write_text(
        "\n".join(
            [
                (
                    '{"label_id":"L1","sensor_event_id":"FH-T1","machine_id":"MACH-01-01-01",'
                    '"observation_time":"2026-01-01T02:00:00Z","prediction_time":"2026-01-01T02:00:00Z",'
                    '"event_time":"2026-01-01T02:00:00Z","label_available_time":"2026-01-01T02:00:00Z",'
                    '"is_anomalous":false,"fault_category":"none","fault_severity":"low",'
                    '"failure_observed_by_prediction_time":false,'
                    '"remaining_useful_life_hours":100.0,"time_to_failure_hours":null,'
                    '"right_censored":true,"maintenance_intervention":false,"recovery_indicator":false}'
                ),
                (
                    '{"label_id":"L2","sensor_event_id":"FH-T2","machine_id":"MACH-01-01-01",'
                    '"observation_time":"2026-01-01T03:00:00Z","prediction_time":"2026-01-01T03:00:00Z",'
                    '"event_time":"2026-01-01T03:00:00Z","label_available_time":"2026-01-01T03:00:00Z",'
                    '"is_anomalous":true,"fault_category":"overheating","fault_severity":"high",'
                    '"failure_observed_by_prediction_time":false,'
                    '"remaining_useful_life_hours":10.0,"time_to_failure_hours":null,'
                    '"right_censored":true,"maintenance_intervention":false,"recovery_indicator":false}'
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    return telemetry, labels


@pytest.fixture
def eda_tmp_config(tmp_path: Path) -> Path:
    root = project_root()
    cfg = tmp_path / "eda.yaml"
    import yaml

    fault_dir = tmp_path / "fault"
    telemetry_path, labels_path = _write_minimal_fault_fixtures(fault_dir)
    payload = {
        "industrial_eda": {
            "profile_version": "test-m08",
            "random_seed": 11,
            "production_events_path": str(
                root / "data" / "interim" / "accepted" / "production_events.jsonl"
            ),
            "quality_checks_path": str(
                root / "data" / "interim" / "accepted" / "quality_checks.csv"
            ),
            "fault_telemetry_path": str(telemetry_path),
            "fault_labels_path": str(labels_path),
            "manufacturing_kpi_directory": None,
            "quality_analytics_directory": None,
            "output_directory": str(tmp_path / "out"),
            "overwrite": True,
            "write_markdown_report": True,
            "write_plots": False,
        }
    }
    cfg.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg


def test_pipeline_deterministic_when_fault_inputs_present(eda_tmp_config: Path) -> None:
    first = run_industrial_eda(eda_tmp_config)
    digest_a = json.loads(
        (first.output_directory / "industrial_eda_manifest.json").read_text(encoding="utf-8")
    )["analytical_evidence"]["artefacts"]["industrial_eda_studies"]["sha256"]
    shutil.rmtree(first.output_directory)
    second = run_industrial_eda(eda_tmp_config)
    digest_b = json.loads(
        (second.output_directory / "industrial_eda_manifest.json").read_text(encoding="utf-8")
    )["analytical_evidence"]["artefacts"]["industrial_eda_studies"]["sha256"]
    assert digest_a == digest_b


def test_validate_existing_run_detects_tampering(eda_tmp_config: Path) -> None:
    result = run_industrial_eda(eda_tmp_config)
    studies_path = result.output_directory / "studies" / "industrial_eda_studies.json"
    studies_path.write_text(studies_path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        validate_existing_run(eda_tmp_config, result.output_directory)


def test_industrial_eda_ci_profile_subprocess() -> None:
    import subprocess
    import sys

    root = project_root()
    env = env_without_pytest_cov()
    subprocess.run(
        [
            sys.executable,
            "scripts/generate_fault_scenarios.py",
            "--config",
            "configs/synthetic_fault_ci.yaml",
            "--output-dir",
            ".generated/ci/fault/raw",
            "--overwrite",
        ],
        cwd=root,
        check=True,
        env=env,
    )
    subprocess.run(["make", "industrial-eda-ci-smoke"], cwd=root, check=True, env=env)
    completed = subprocess_run_m08(root, env)
    assert completed.returncode == 0, completed.stderr
    studies = json.loads(
        (root / ".generated/ci/industrial_eda/studies/industrial_eda_studies.json").read_text(
            encoding="utf-8"
        )
    )
    study_b = next(item for item in studies if item["study_id"] == "study_b_manufacturing_quality")
    assert "spc_capability_reuse" in study_b["inferential"]


def subprocess_run_m08(root: Path, env: dict[str, str]) -> object:
    import subprocess
    import sys

    return subprocess.run(
        [
            sys.executable,
            "-m",
            "manufacturing_intelligence.industrial_eda",
            "--config",
            str(root / "configs" / "industrial_eda_ci.yaml"),
            "--overwrite",
        ],
        cwd=root,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )


def test_repeated_observations_suppress_row_level_inference() -> None:
    result = suppressed_row_level_comparison(
        np.array([1.0, 1.1, 1.2, 1.3, 1.4, 1.5]),
        np.array([2.0, 2.1, 2.2, 2.3, 2.4, 2.5]),
        reason_code="pseudoreplication_row_level_readings",
        message="Repeated readings on the same asset.",
        group_a_label="healthy",
        group_b_label="anomalous",
    )
    assert result.p_value is None
    assert result.test_name == "unavailable"
    assert result.effect_size is not None
    assert result.effect_size_name == "cohens_d_descriptive"


def test_insufficient_independent_units_suppresses_comparison() -> None:
    comparison = compare_two_groups_independent_units(
        np.array([1.0, 2.0, 3.0]),
        np.array([4.0, 5.0, 6.0]),
        independent_units_a=2,
        independent_units_b=2,
    )
    assert comparison.p_value is None
    assert any(
        limitation.code == "insufficient_independent_units" for limitation in comparison.limitations
    )


def test_mean_ci_suppressed_when_observations_exceed_independent_units() -> None:
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    ci = mean_confidence_interval_independent_units(
        values,
        independent_unit_count=2,
        observation_count=6,
    )
    assert ci.lower is None
    assert ci.upper is None
    assert any(
        limitation.code == "pseudoreplication_repeated_observations_per_unit"
        for limitation in ci.limitations
    )


def test_valid_independent_sample_reference_case() -> None:
    values = np.array([55.0, 56.0, 57.0, 58.0, 59.0, 60.0])
    ci = mean_confidence_interval_independent_units(
        values,
        independent_unit_count=6,
        observation_count=6,
    )
    assert ci.lower is not None
    assert ci.upper is not None


def test_quality_inspection_units_use_machines_not_batch_uniqueness() -> None:
    from manufacturing_intelligence.industrial_eda.sampling_units import (
        quality_inspection_unit_metadata,
    )

    root = project_root()
    frame = pd.read_csv(root / "data" / "interim" / "accepted" / "quality_checks.csv")
    subset = frame.loc[frame["quality_metric"] == "diameter_mm"]
    meta = quality_inspection_unit_metadata(subset)
    assert meta["distinct_batch_ids"] == meta["observation_count"]
    assert meta["batch_id_uniqueness_implies_independence"] is False
    assert meta["distinct_machine_ids"] == 2
    assert meta["independent_unit_count"] == 2


def test_study_b_invalidates_pooled_mean_and_suppresses_per_metric_ci() -> None:
    root = project_root()
    study = run_manufacturing_quality_study(
        root / "data" / "interim" / "accepted" / "quality_checks.csv",
        quality_analytics_directory=None,
    )
    summary = study.descriptive["measured_value_summary"]
    assert summary["cross_metric_mean_valid"] is False
    assert summary["reportable_mean"] is None
    assert study.inferential["measured_value_pooled_mean_ci"]["point_estimate"] is None
    torque = study.inferential["measured_value_mean_ci_by_metric"]["torque_nm"]
    ci = torque["mean_ci"]
    assert ci["lower"] is None
    assert ci["upper"] is None
    pairs = study.inferential["process_quality_correlations_by_metric"]["torque_nm"][
        "inspection_row_pairs"
    ]
    assert all(
        item.get("pearson") is None or item["pearson"].get("p_value") is None for item in pairs
    )
    assert torque["unit_metadata"]["independent_unit_count"] == 2


def test_study_d_suppresses_pooled_correlation_and_stratifies_by_metric() -> None:
    root = project_root()
    study = run_cross_domain_study(
        root / "data" / "interim" / "accepted" / "production_events.jsonl",
        root / "data" / "interim" / "accepted" / "quality_checks.csv",
        telemetry_path=None,
    )
    pooled = study.inferential["cycle_time_vs_measured_value_pooled"]
    assert pooled["inferential_status"] == "suppressed"
    assert pooled["pearson"] is None
    torque = study.inferential["cycle_time_vs_measured_value_by_metric"]["torque_nm"]
    correlation = torque["cycle_time_vs_measured_value"]
    assert correlation["pearson"] is None or correlation["pearson"]["p_value"] is None
    assert correlation["independent_unit_count"] == 2
    assert any(
        item["code"] in ("insufficient_pairs", "insufficient_independent_units")
        for item in correlation["limitations"]
    )


def test_correlation_suppressed_when_independent_units_insufficient() -> None:
    result = pearson_spearman_pair_independent_units(
        np.array([1.0, 2.0, 3.0]),
        np.array([2.0, 4.0, 6.0]),
        independent_unit_count=2,
        observation_count=10,
        x_name="x",
        y_name="y",
    )
    assert result["pearson"]["p_value"] is None
    assert result["pearson"]["inferential_status"] == "suppressed"


def test_incompatible_measurement_pooling_flagged() -> None:
    frame = pd.DataFrame(
        {
            "quality_metric": ["torque_nm", "torque_nm", "diameter_mm", "diameter_mm"],
            "measured_value": [10.0, 11.0, 20.0, 21.0],
        }
    )
    assessment = assess_measurement_comparability(
        frame,
        metric_column="quality_metric",
        value_column="measured_value",
    )
    assert assessment["pooling_allowed"] is False
    assert assessment["reason"] == "incompatible_measurement_characteristics"


def test_study_c_suppresses_unsupported_telemetry_inference(tmp_path: Path) -> None:
    telemetry, labels = _write_minimal_fault_fixtures(tmp_path / "fault")
    extra = []
    for index in range(4, 10):
        extra.append(
            f'{{"sensor_event_id":"FH-T{index}","timestamp":"2026-01-01T04:00:00Z",'
            f'"plant_id":"PLANT-01","line_id":"LINE-01-01","machine_id":"MACH-01-01-02",'
            f'"sensor_id":"S2","sensor_type":"temperature","measurement":{60 + index}.0,'
            f'"measurement_unit":"celsius","warning_threshold":78.0,'
            f'"critical_threshold":90.0,"threshold_status":"normal",'
            f'"runtime_hours":1.0,"service_hours_since_maintenance":1.0,'
            f'"degradation_index":0.1,"operating_mode":"production",'
            f'"maintenance_state":"none"}}'
        )
    telemetry.write_text(
        telemetry.read_text(encoding="utf-8") + "\n".join(extra) + "\n",
        encoding="utf-8",
    )
    study = run_equipment_telemetry_study(telemetry, labels)
    comparison = study.inferential["healthy_vs_anomalous_measurement"]
    assert comparison["p_value"] is None
    machine_level = comparison["machine_level"]
    assert machine_level["p_value"] is None


def test_spc_capability_provenance_when_directory_present(tmp_path: Path) -> None:
    from manufacturing_intelligence.industrial_eda.io import load_optional_capability_summary

    quality_dir = tmp_path / "quality"
    quality_dir.mkdir()
    capability = quality_dir / "process_capability.csv"
    capability.write_text("metric,cpk\nsurface,1.2\n", encoding="utf-8")
    manifest = quality_dir / "quality-manifest.json"
    manifest.write_text('{"manifest_version":"1"}\n', encoding="utf-8")
    summary = load_optional_capability_summary(quality_dir)
    assert summary is not None
    assert summary["quality_manifest_sha256"] is not None


def test_historical_data_quality_report_checksum_unchanged() -> None:
    report = project_root() / "reports" / "data_quality_report.md"
    if not report.is_file():
        pytest.skip("historical report not present")
    digest = sha256_file(report)
    assert digest == "f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e"

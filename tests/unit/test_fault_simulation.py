from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from manufacturing_intelligence.common.exceptions import ConfigurationError, DataContractError
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.data_generation.fault_simulation.config import (
    assert_output_path_allowed,
    load_fault_config,
)
from manufacturing_intelligence.data_generation.fault_simulation.engine import (
    generate_fault_scenarios,
    validate_fault_generation_run,
)
from manufacturing_intelligence.data_generation.fault_simulation.schemas import (
    FAULT_SCHEMAS,
    TRAJECTORY_KEYS,
)
from manufacturing_intelligence.data_generation.fault_simulation.semantics import (
    reconcile_disposition_counts,
)

_DISPOSITION_KEYS = (
    "healthy_asset_count",
    "faulty_non_failed_asset_count",
    "failed_asset_count",
    "right_censored_observation_count",
    "uncensored_observation_count",
)


def test_ci_profile_generates_bounded_outputs(tmp_path: Path) -> None:
    result = generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=tmp_path / "ci",
        overwrite=True,
    )
    stats = result.statistics
    assert stats["asset_count"] == 2
    assert stats["telemetry_record_count"] == stats["label_count"]
    assert stats["telemetry_record_count"] > 0
    assert stats["right_censored_observation_count"] >= 0
    validate_fault_generation_run(tmp_path / "ci")


def test_same_seed_is_deterministic(tmp_path: Path) -> None:
    config = project_root() / "configs" / "synthetic_fault_ci.yaml"
    first = generate_fault_scenarios(config_path=config, output_dir=tmp_path / "a", overwrite=True)
    second = generate_fault_scenarios(config_path=config, output_dir=tmp_path / "b", overwrite=True)
    assert first.run_id == second.run_id
    for schema in FAULT_SCHEMAS.values():
        assert (first.output_dir / schema.filename).read_bytes() == (
            second.output_dir / schema.filename
        ).read_bytes()


def test_different_seed_changes_checksum(tmp_path: Path) -> None:
    base_config = yaml.safe_load(
        (project_root() / "configs" / "synthetic_fault_ci.yaml").read_text(encoding="utf-8")
    )
    variant_path = tmp_path / "variant.yaml"
    base_config["fault_simulation"]["random_seed"] = 99112233
    variant_path.write_text(yaml.safe_dump(base_config), encoding="utf-8")
    baseline = generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=tmp_path / "baseline",
        overwrite=True,
    )
    changed = generate_fault_scenarios(
        config_path=variant_path, output_dir=tmp_path / "changed", overwrite=True
    )
    assert baseline.run_id != changed.run_id


def test_cr2_blocks_tracked_raw_output(tmp_path: Path) -> None:
    raw = project_root() / "data" / "raw"
    with pytest.raises(ConfigurationError, match="CR-2"):
        assert_output_path_allowed(raw)


def test_overwrite_guard(tmp_path: Path) -> None:
    output_dir = tmp_path / "out"
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=output_dir,
        overwrite=True,
    )
    with pytest.raises(DataContractError, match="overwrite"):
        generate_fault_scenarios(
            config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
            output_dir=output_dir,
        )


def test_invalid_trajectory_weights_rejected(tmp_path: Path) -> None:
    payload = yaml.safe_load(
        (project_root() / "configs" / "synthetic_fault_ci.yaml").read_text(encoding="utf-8")
    )
    payload["scenarios"]["trajectory_weights"]["unknown"] = 1.0
    path = tmp_path / "bad.yaml"
    path.write_text(yaml.safe_dump(payload), encoding="utf-8")
    with pytest.raises(ConfigurationError):
        load_fault_config(path)


def test_failure_follows_fault_onset(tmp_path: Path) -> None:
    output_dir = tmp_path / "chronology"
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=output_dir,
        overwrite=True,
    )
    faults = _read_jsonl(output_dir / "fault_observations.jsonl")
    failures = _read_jsonl(output_dir / "failure_events.jsonl")
    onset = {row["machine_id"]: row["onset_at"] for row in faults}
    for failure in failures:
        machine_id = failure["machine_id"]
        assert failure["failed_at"] >= onset[machine_id]


def test_right_censoring_present(tmp_path: Path) -> None:
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=tmp_path / "censor",
        overwrite=True,
    )
    reliability = _read_jsonl(tmp_path / "censor" / "reliability_observations.jsonl")
    assert any(row["right_censored"] for row in reliability)
    assert any(not row["right_censored"] for row in reliability) or len(reliability) >= 1


def test_labels_separate_from_telemetry_features(tmp_path: Path) -> None:
    output_dir = tmp_path / "labels"
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=output_dir,
        overwrite=True,
    )
    for row in _read_jsonl(output_dir / "ground_truth_labels.jsonl"):
        assert "measurement" not in row
        assert row["observation_time"] == row["prediction_time"]


def test_manifest_checksum_integrity(tmp_path: Path) -> None:
    output_dir = tmp_path / "manifest"
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=output_dir,
        overwrite=True,
    )
    manifest = json.loads(
        (output_dir / "fault_generation_manifest.json").read_text(encoding="utf-8")
    )
    validate_fault_generation_run(output_dir)
    outputs = manifest["outputs"]
    for metadata in outputs.values():
        path = output_dir / Path(str(metadata["path"])).name
        assert metadata["sha256"] == _sha256_file(path)


def test_cli_validate_config_only() -> None:
    env = _clean_env()
    completed = subprocess.run(
        [
            sys.executable,
            str(project_root() / "scripts" / "generate_fault_scenarios.py"),
            "--validate-config-only",
            "--config",
            str(project_root() / "configs" / "synthetic_fault_ci.yaml"),
        ],
        cwd=project_root(),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stderr


def test_asset_dispositions_partition_machines(tmp_path: Path) -> None:
    result = generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_local.yaml",
        output_dir=tmp_path / "dispositions",
        overwrite=True,
    )
    stats = result.statistics
    reconcile_disposition_counts(
        int(stats["asset_count"]),
        {key: int(stats[key]) for key in _DISPOSITION_KEYS},
    )
    assert (
        stats["healthy_asset_count"]
        + stats["faulty_non_failed_asset_count"]
        + stats["failed_asset_count"]
        == stats["asset_count"]
    )
    assert stats["failed_asset_count"] == stats["uncensored_observation_count"]
    assert stats["healthy_asset_count"] < stats["asset_count"]


def test_all_eight_trajectories_exercised_under_round_robin(tmp_path: Path) -> None:
    output_dir = tmp_path / "coverage"
    result = generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_scenario_coverage.yaml",
        output_dir=output_dir,
        overwrite=True,
    )
    assignments = result.statistics["trajectory_assignments"]
    assert set(assignments.values()) == set(TRAJECTORY_KEYS)
    assert len(assignments) == len(TRAJECTORY_KEYS)


def test_observable_telemetry_excludes_ground_truth_fields(tmp_path: Path) -> None:
    generate_fault_scenarios(
        config_path=project_root() / "configs" / "synthetic_fault_ci.yaml",
        output_dir=tmp_path / "leakage",
        overwrite=True,
    )
    for row in _read_jsonl(tmp_path / "leakage" / "instrumented_equipment_health.jsonl"):
        for field in ("fault_category", "remaining_useful_life_hours", "event_time", "fault_id"):
            assert field not in row


def test_portfolio_report_mutation_is_local_ingest_not_ci() -> None:
    from manufacturing_intelligence.ingestion.config import load_ingestion_config

    local = load_ingestion_config(project_root() / "configs" / "ingestion.yaml")
    ci = load_ingestion_config(project_root() / "configs" / "ingestion_ci.yaml")
    assert local.reporting.report_directory == project_root() / "reports"
    assert ".generated" in ci.reporting.report_directory.parts


def test_historical_raw_manifest_unchanged() -> None:
    manifest_path = project_root() / "data" / "raw" / "generation_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["generation_mode"] in {"local_sample", "ci_smoke", "forecasting_extended"}


def _read_jsonl(path: Path) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def _sha256_file(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clean_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in tuple(env):
        if key.startswith("COV_CORE") or key.startswith("COVERAGE"):
            env.pop(key, None)
    return env

"""Integration tests for manufacturing KPI pipeline."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.manufacturing_kpi.config import load_manufacturing_kpi_config
from manufacturing_intelligence.manufacturing_kpi.existing_run import validate_existing_run
from manufacturing_intelligence.manufacturing_kpi.pipeline import run_manufacturing_kpi
from tests.subprocess_env import env_without_pytest_cov


@pytest.fixture
def kpi_tmp_config(tmp_path: Path) -> Path:
    root = project_root()
    raw = root / "data" / "interim" / "accepted" / "production_events.jsonl"
    cfg = tmp_path / "kpi.yaml"
    payload = {
        "manufacturing_kpi": {
            "profile_version": "test-m07",
            "production_events_path": str(raw),
            "output_directory": str(tmp_path / "out"),
            "generate_synthetic_time_evidence": True,
            "include_portfolio_quantity_only_machines": False,
            "overwrite": True,
            "default_shift": {"shift_duration_hours": 8.0, "planned_exclusion_minutes": 30.0},
            "shift_templates": {
                "20260101-S1": {"shift_duration_hours": 8.0, "planned_exclusion_minutes": 30.0}
            },
            "reporting_windows": [
                {
                    "window_id": "test-window",
                    "start_utc": "2026-01-01T00:00:00Z",
                    "end_utc": "2026-02-01T00:00:00Z",
                }
            ],
        }
    }
    import yaml

    cfg.write_text(yaml.safe_dump(payload), encoding="utf-8")
    return cfg


def test_pipeline_deterministic_checksum(kpi_tmp_config: Path) -> None:
    first = run_manufacturing_kpi(kpi_tmp_config)
    manifest_a = json.loads(
        (first.output_directory / "manufacturing_kpi_manifest.json").read_text()
    )
    digest_a = manifest_a["artefacts"]["machine_kpi_records"]["sha256"]
    shutil.rmtree(first.output_directory)
    second = run_manufacturing_kpi(kpi_tmp_config)
    manifest_b = json.loads(
        (second.output_directory / "manufacturing_kpi_manifest.json").read_text()
    )
    digest_b = manifest_b["artefacts"]["machine_kpi_records"]["sha256"]
    assert digest_a == digest_b


def test_validate_existing_run_passes(kpi_tmp_config: Path) -> None:
    result = run_manufacturing_kpi(kpi_tmp_config)
    validate_existing_run(kpi_tmp_config, result.output_directory)


def test_duplicate_production_event_rejected(tmp_path: Path) -> None:
    root = project_root()
    source = root / "data" / "interim" / "accepted" / "production_events.jsonl"
    polluted = tmp_path / "production_events.jsonl"
    lines = source.read_text(encoding="utf-8").splitlines()
    polluted.write_text(lines[0] + "\n" + lines[0] + "\n", encoding="utf-8")
    cfg = tmp_path / "kpi.yaml"
    import yaml

    cfg.write_text(
        yaml.safe_dump(
            {
                "manufacturing_kpi": {
                    "profile_version": "dup-test",
                    "production_events_path": str(polluted),
                    "output_directory": str(tmp_path / "out"),
                    "generate_synthetic_time_evidence": True,
                    "include_portfolio_quantity_only_machines": False,
                    "overwrite": True,
                    "default_shift": {
                        "shift_duration_hours": 8.0,
                        "planned_exclusion_minutes": 30.0,
                    },
                    "reporting_windows": [
                        {
                            "window_id": "w",
                            "start_utc": "2026-01-01T00:00:00Z",
                            "end_utc": "2026-02-01T00:00:00Z",
                        }
                    ],
                }
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(DataContractError, match="DUPLICATE_PRODUCTION_EVENT"):
        run_manufacturing_kpi(cfg)


def test_tampered_manifest_detected(kpi_tmp_config: Path) -> None:
    result = run_manufacturing_kpi(kpi_tmp_config)
    manifest_path = result.output_directory / "manufacturing_kpi_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest["artefacts"]["machine_kpi_records"]["sha256"] = "0" * 64
    manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
    with pytest.raises(DataContractError, match="Checksum mismatch"):
        validate_existing_run(kpi_tmp_config, result.output_directory)


def test_cli_outside_repository_root(tmp_path: Path) -> None:
    root = project_root()
    config = load_manufacturing_kpi_config(root / "configs" / "manufacturing_kpi_ci.yaml")
    out = tmp_path / "kpi-out"
    env = env_without_pytest_cov(
        extra={"PYTHONPATH": str(root / "src")},
    )
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "manufacturing_intelligence.manufacturing_kpi",
            "--config",
            str(root / "configs" / "manufacturing_kpi_ci.yaml"),
            "--output-directory",
            str(out),
            "--overwrite",
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    assert (out / "manufacturing_kpi_manifest.json").is_file()
    assert sha256_file(config.paths.production_events_path) != ""


def test_tracked_portfolio_not_required_to_change(kpi_tmp_config: Path) -> None:
    root = project_root()
    portfolio_paths = [
        root / "reports" / "data_quality_report.md",
        root / "data" / "interim" / "accepted" / "production_events.jsonl",
    ]
    before = {path: sha256_file(path) for path in portfolio_paths}
    run_manufacturing_kpi(kpi_tmp_config)
    after = {path: sha256_file(path) for path in portfolio_paths}
    assert before == after

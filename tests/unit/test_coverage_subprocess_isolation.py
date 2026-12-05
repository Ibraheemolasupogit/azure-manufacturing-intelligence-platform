"""Regression: subprocesses must not inherit pytest-cov parallel coverage injection."""

from __future__ import annotations

import glob
import os
import subprocess
import sys
from pathlib import Path

from manufacturing_intelligence.common.paths import project_root
from tests.subprocess_env import env_without_pytest_cov, pytest_cov_injection_present
from tests.unit.test_ingestion_pipeline import write_isolated_cli_ingestion_config


def test_pytest_cov_injection_detected_under_cov_run() -> None:
    assert pytest_cov_injection_present(), (
        "This test must run under pytest with --cov so subprocess isolation is exercised."
    )


def test_env_without_pytest_cov_strips_injection_keys() -> None:
    polluted = {
        "COVERAGE_PROCESS_START": "coverage.process_startup;sitecustomize",
        "COV_CORE_DATAFILE": ".coverage.child",
        "COV_CORE_CONFIG": "/tmp/coveragerc",
        "PATH": "/usr/bin",
    }
    cleaned = env_without_pytest_cov(polluted)
    assert not pytest_cov_injection_present(cleaned)
    assert cleaned["PATH"] == "/usr/bin"


def test_ingestion_cli_subprocess_does_not_leave_parallel_coverage_files(
    tmp_path: Path,
) -> None:
    root = project_root()
    before = set(glob.glob(str(root / ".coverage.*")))
    config_path = write_isolated_cli_ingestion_config(tmp_path)
    src_path = str(root / "src")
    env = env_without_pytest_cov(
        extra={
            "PYTHONPATH": os.pathsep.join(
                [p for p in (src_path, os.environ.get("PYTHONPATH", "")) if p]
            )
        }
    )
    # Nested CLI must not pick up parent's COVERAGE_PROCESS_START.
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "manufacturing_intelligence.ingestion",
            "--config",
            str(config_path),
            "--overwrite",
        ],
        cwd=tmp_path,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    after = set(glob.glob(str(root / ".coverage.*")))
    assert after == before, (
        f"CLI subprocess wrote new parallel coverage databases; new files={sorted(after - before)}"
    )

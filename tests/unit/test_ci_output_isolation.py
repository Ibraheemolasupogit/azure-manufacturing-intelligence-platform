from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.common.hashing import sha256_file
from manufacturing_intelligence.common.paths import project_root
from manufacturing_intelligence.genai.existing_run import validate_existing_run
from manufacturing_intelligence.ingestion.config import load_ingestion_config
from manufacturing_intelligence.ingestion.pipeline import run_ingestion
from tests.subprocess_env import env_without_pytest_cov

_PORTFOLIO_PREFIXES = ("reports/", "data/raw/", "data/interim/", "outputs/")

CATALOGUE_DATA_QUALITY_REPORT_SHA256 = (
    "f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e"
)


def _git_tracked_portfolio_paths() -> list[Path]:
    root = project_root()
    paths: list[Path] = []
    for prefix in _PORTFOLIO_PREFIXES:
        result = subprocess.run(
            ["git", "ls-files", prefix],
            cwd=root,
            check=True,
            capture_output=True,
            text=True,
        )
        paths.extend(root / line for line in result.stdout.splitlines() if line)
    return sorted(paths)


def _path_hashes(paths: list[Path]) -> dict[str, str]:
    return {path.relative_to(project_root()).as_posix(): sha256_file(path) for path in paths}


def test_ingestion_ci_report_directory_is_isolated() -> None:
    config = load_ingestion_config(project_root() / "configs" / "ingestion_ci.yaml")
    report_dir = config.reporting.report_directory
    root = project_root()
    assert root in report_dir.parents or report_dir == root
    assert ".generated" in report_dir.parts
    assert report_dir != root / "reports"


def test_ingestion_ci_run_writes_markdown_only_under_generated_reports() -> None:
    root = project_root()
    tracked_before = _path_hashes(_git_tracked_portfolio_paths())
    isolated_report = root / ".generated" / "ci" / "reports" / "data_quality_report.md"

    try:
        run_ingestion(
            config_path=root / "configs" / "ingestion_ci.yaml",
            overwrite=True,
        )
        assert isolated_report.is_file()
        tracked_after = _path_hashes(_git_tracked_portfolio_paths())
        assert tracked_after == tracked_before
    finally:
        shutil.rmtree(root / ".generated" / "ci" / "reports", ignore_errors=True)


def test_validate_genai_reports_expected_and_actual_hash_on_portfolio_drift() -> None:
    portfolio_report = project_root() / "reports" / "data_quality_report.md"
    original = portfolio_report.read_text(encoding="utf-8")
    try:
        portfolio_report.write_text(f"{original}\n", encoding="utf-8")
        with pytest.raises(DataContractError) as exc_info:
            validate_existing_run(Path("configs/genai.yaml"))
        message = str(exc_info.value)
        assert "GENAI_CATALOGUE_HASH_MISMATCH" in message
        assert "EVID-006-ingestion-markdown_report" in message
        assert "expected=" in message
        assert "actual=" in message
        assert "reports/data_quality_report.md" in message
    finally:
        portfolio_report.write_text(original, encoding="utf-8")


def test_local_ingest_invalidates_validate_genai_until_portfolio_restored() -> None:
    root = project_root()
    tracked_before = _path_hashes(_git_tracked_portfolio_paths())
    try:
        run_ingestion(config_path=root / "configs" / "ingestion.yaml", overwrite=True)
        tracked_after = _path_hashes(_git_tracked_portfolio_paths())
        assert tracked_after != tracked_before
        with pytest.raises(DataContractError, match="GENAI_CATALOGUE_HASH_MISMATCH"):
            validate_existing_run(Path("configs/genai.yaml"))
    finally:
        subprocess.run(
            ["git", "checkout", "--", "reports/", "data/interim/_metadata"],
            cwd=root,
            check=True,
        )


def test_m04_ci_smoke_sequence_preserves_validate_genai() -> None:
    root = project_root()
    python = root / ".venv" / "bin" / "python"
    tracked_before = _path_hashes(_git_tracked_portfolio_paths())
    try:
        fault_script = "scripts/generate_fault_scenarios.py"
        fault_out = ".generated/ci/fault/raw"
        steps = [
            [
                str(python),
                fault_script,
                "--config",
                "configs/synthetic_fault_ci.yaml",
                "--output-dir",
                fault_out,
                "--overwrite",
            ],
            [str(python), fault_script, "--validate-existing", "--output-dir", fault_out],
            ["make", "generate-data-ci"],
            ["make", "ingest-ci"],
        ]
        for command in steps:
            subprocess.run(command, cwd=root, check=True, env=env_without_pytest_cov())
        validate_existing_run(Path("configs/genai.yaml"))
        assert _path_hashes(_git_tracked_portfolio_paths()) == tracked_before
    finally:
        shutil.rmtree(root / ".generated" / "ci", ignore_errors=True)


def test_ingestion_cli_outside_repo_preserves_tracked_data_quality_report(
    tmp_path: Path,
) -> None:
    """Regression: isolated CLI config must not rewrite tracked portfolio report."""
    from tests.unit.test_ingestion_pipeline import write_isolated_cli_ingestion_config

    root = project_root()
    portfolio_report = root / "reports" / "data_quality_report.md"
    digest_before = sha256_file(portfolio_report)
    assert digest_before == CATALOGUE_DATA_QUALITY_REPORT_SHA256
    config_path = write_isolated_cli_ingestion_config(tmp_path)
    src_path = str(root / "src")
    env = env_without_pytest_cov(
        extra={
            "PYTHONPATH": os.pathsep.join(
                [p for p in (src_path, os.environ.get("PYTHONPATH", "")) if p]
            )
        }
    )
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
    assert sha256_file(portfolio_report) == digest_before


def test_ingestion_ci_run_preserves_tracked_data_quality_report() -> None:
    root = project_root()
    portfolio_report = root / "reports" / "data_quality_report.md"
    digest_before = sha256_file(portfolio_report)

    try:
        run_ingestion(
            config_path=root / "configs" / "ingestion_ci.yaml",
            overwrite=True,
        )
        assert sha256_file(portfolio_report) == digest_before
    finally:
        shutil.rmtree(root / ".generated" / "ci" / "reports", ignore_errors=True)

from __future__ import annotations

import importlib.metadata
import re
import subprocess

import manufacturing_intelligence
from manufacturing_intelligence.common.paths import project_root


def test_requires_python_is_3_11_series() -> None:
    pyproject = (project_root() / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'requires-python\s*=\s*"([^"]+)"', pyproject)
    assert match is not None
    assert match.group(1) == ">=3.11,<3.12"


def test_python_version_pin_exists() -> None:
    pin = (project_root() / ".python-version").read_text(encoding="utf-8").strip()
    assert pin == "3.11"


def test_uv_lock_exists() -> None:
    assert (project_root() / "uv.lock").is_file()


def test_lockfile_is_consistent() -> None:
    root = project_root()
    result = subprocess.run(
        ["uv", "lock", "--check"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr or result.stdout


def test_makefile_uses_managed_python() -> None:
    makefile = (project_root() / "Makefile").read_text(encoding="utf-8")
    assert "VENV ?= .venv" in makefile
    assert "PYTHON ?= $(VENV)/bin/python" in makefile
    assert "$(UV) sync --frozen --extra dev" in makefile
    assert "chflags -R nohidden $(VENV)" in makefile


def test_ci_workflow_uses_uv_and_frozen_sync() -> None:
    workflow = (project_root() / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "astral-sh/setup-uv" in workflow
    assert "uv sync --frozen --extra dev" in workflow  # CI invokes uv directly
    assert "verify_environment.py" in workflow


def test_mypy_and_ruff_target_python_3_11() -> None:
    pyproject = (project_root() / "pyproject.toml").read_text(encoding="utf-8")
    assert 'python_version = "3.11"' in pyproject
    assert 'target-version = "py311"' in pyproject


def test_pytest_pythonpath_preserved() -> None:
    pyproject = (project_root() / "pyproject.toml").read_text(encoding="utf-8")
    assert 'pythonpath = ["."]' in pyproject


def test_dev_optional_includes_types_pyyaml() -> None:
    pyproject = (project_root() / "pyproject.toml").read_text(encoding="utf-8")
    assert "types-PyYAML" in pyproject


def test_development_environment_documentation_exists() -> None:
    path = project_root() / "docs/engineering/development-environment.md"
    assert path.is_file()
    content = path.read_text(encoding="utf-8")
    assert "uv.lock" in content
    assert "3.11" in content


def test_verify_environment_script_exists() -> None:
    assert (project_root() / "scripts/verify_environment.py").is_file()


def test_pre_commit_uses_locked_ruff_via_uv() -> None:
    config = (project_root() / ".pre-commit-config.yaml").read_text(encoding="utf-8")
    assert "repo: local" in config
    assert "uv run --frozen ruff check" in config
    assert "uv run --frozen ruff format" in config
    assert "ruff-pre-commit" not in config
    locked_ruff = importlib.metadata.version("ruff")
    assert locked_ruff.startswith("0.17.")


def test_package_still_imports() -> None:
    assert manufacturing_intelligence.__version__ == "0.1.0"


def test_cli_outside_repo_tests_use_managed_interpreter() -> None:
    """Subprocess CLIs must use sys.executable, not PATH python3 (CI installs only in .venv)."""
    tests_dir = project_root() / "tests" / "unit"
    offenders: list[str] = []
    for path in sorted(tests_dir.glob("test_*_pipeline.py")):
        text = path.read_text(encoding="utf-8")
        if "test_cli_works_outside_repository_root" not in text:
            continue
        if '"python3"' in text:
            offenders.append(path.name)
    assert not offenders, offenders

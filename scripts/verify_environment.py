"""Verify the managed Python 3.11 development environment and lockfile consistency."""

from __future__ import annotations

import importlib.metadata
import subprocess
import sys
from pathlib import Path


def project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    raise RuntimeError("Unable to locate repository root.")


def _parse_requires_python(constraint: str) -> tuple[int, int, int | None, int | None]:
    """Parse a simple requires-python constraint into minimum and exclusive maximum bounds."""
    minimum = (3, 11)
    maximum: tuple[int, int] | None = None
    for segment in constraint.split(","):
        segment = segment.strip()
        if segment.startswith(">="):
            version = segment.removeprefix(">=").strip()
            major, minor, *_ = (int(part) for part in version.split("."))
            minimum = (major, minor)
        elif segment.startswith("<"):
            version = segment.lstrip("<").strip()
            major, minor, *_ = (int(part) for part in version.split("."))
            maximum = (major, minor)
    if maximum is None:
        return minimum[0], minimum[1], None, None
    return minimum[0], minimum[1], maximum[0], maximum[1]


def _read_requires_python(root: Path) -> str:
    pyproject = (root / "pyproject.toml").read_text(encoding="utf-8")
    for line in pyproject.splitlines():
        stripped = line.strip()
        if stripped.startswith("requires-python"):
            _, value = stripped.split("=", maxsplit=1)
            return value.strip().strip('"')
    raise RuntimeError("requires-python not found in pyproject.toml")


def _version_in_range(
    major: int,
    minor: int,
    min_major: int,
    min_minor: int,
    max_major: int | None,
    max_minor: int | None,
) -> bool:
    current = (major, minor)
    minimum = (min_major, min_minor)
    if current < minimum:
        return False
    if max_major is None or max_minor is None:
        return True
    return current < (max_major, max_minor)


def _clear_macos_hidden_venv(root: Path) -> None:
    if sys.platform != "darwin":
        return
    venv = root / ".venv"
    if not venv.is_dir():
        return
    subprocess.run(
        ["chflags", "-R", "nohidden", str(venv)],
        check=False,
        capture_output=True,
        text=True,
    )


def _run_uv(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["uv", *args],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )


def main() -> int:
    root = project_root()
    _clear_macos_hidden_venv(root)
    requires_python = _read_requires_python(root)
    min_major, min_minor, max_major, max_minor = _parse_requires_python(requires_python)

    major, minor = sys.version_info.major, sys.version_info.minor
    supported = _version_in_range(major, minor, min_major, min_minor, max_major, max_minor)

    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version.split()[0]}")
    print(f"requires-python: {requires_python}")
    print(f"Supported interpreter: {'yes' if supported else 'NO'}")

    if not supported:
        print(
            "ERROR: Active interpreter is outside the supported range. "
            "Use `uv sync --extra dev` to create the managed .venv.",
            file=sys.stderr,
        )
        return 1

    lockfile = root / "uv.lock"
    if not lockfile.is_file():
        print("ERROR: uv.lock is missing.", file=sys.stderr)
        return 1

    lock_check = _run_uv(root, "lock", "--check")
    lock_ok = lock_check.returncode == 0
    print(f"uv lock consistency: {'ok' if lock_ok else 'OUT OF DATE'}")
    if not lock_ok:
        if lock_check.stderr:
            print(lock_check.stderr.strip(), file=sys.stderr)
        return 1

    for distribution in ("ruff", "mypy", "pytest"):
        try:
            version = importlib.metadata.version(distribution)
        except importlib.metadata.PackageNotFoundError:
            print(f"ERROR: {distribution} is not installed in this environment.", file=sys.stderr)
            return 1
        print(f"{distribution}: {version}")

    try:
        importlib.import_module("manufacturing_intelligence")
    except ModuleNotFoundError:
        print(
            "ERROR: Editable install is not importable. On macOS, run `make install` to clear "
            "hidden flags on `.venv`, then retry.",
            file=sys.stderr,
        )
        return 1

    print("Environment verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

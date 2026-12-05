# Development Environment

The repository standardises on **Python 3.11.x** for local development, testing, and GitHub Actions. Mypy is configured for `python_version = "3.11"` and Ruff targets `py311`. Using Python 3.12 or later locally with the same mypy settings can produce spurious type errors (for example from NumPy stub syntax that does not match the 3.11 typing target).

## Supported interpreter

| Policy | Value |
| --- | --- |
| `requires-python` | `>=3.11,<3.12` |
| Pin file | `.python-version` → `3.11` |
| CI | Ubuntu + `setup-python` from `.python-version` |

Python 3.12+ is **not** supported until a future upgrade milestone re-validates mypy, dependencies, and CI on a newer interpreter.

## Dependency management

Dependencies are declared in `pyproject.toml`. Runtime packages live under `[project.dependencies]`; development tools under `[project.optional-dependencies].dev`.

**uv** with a committed **`uv.lock`** is the authoritative install path. The lock pins exact resolved versions for runtime and dev dependencies on Python 3.11.

`requirements-dev.txt` remains a one-line convenience pointer (`-e ".[dev]"`) for editors and legacy workflows; it must not introduce versions that conflict with `pyproject.toml` or `uv.lock`.

### Why uv (trade-off)

| Approach | Strengths | Limitations |
| --- | --- | --- |
| **pip + venv** | Ubiquitous, no extra tooling | No first-class lockfile in-repo; easy drift between machines |
| **pip-tools** (`requirements.in` → `.txt`) | Mature pinning | Duplicate manifest files; slower resolution; weaker editable-project ergonomics |
| **uv + `uv.lock`** | Fast resolution, single lock, `uv sync --frozen` parity with CI | Contributors install uv (small, static binary) |

uv was chosen to satisfy enterprise reproducibility (exact pins, lock consistency checks) without maintaining parallel requirement files.

## Bootstrap

Prerequisites: [uv](https://docs.astral.sh/uv/) and network access for the first sync.

```bash
cd azure-manufacturing-intelligence-platform
uv sync --frozen --extra dev    # or: make install
```

This creates `.venv/` using `.python-version`, installs the locked dependency set, and installs the package in editable mode.

Verify the environment:

```bash
make verify-environment
```

## Pre-commit hooks

`.pre-commit-config.yaml` runs **Ruff through `uv run --frozen`**, so hook versions match `uv.lock` (same policy as `make lint` / `make format`). Install the [pre-commit](https://pre-commit.com/) CLI, run `make install`, then:

```bash
pre-commit install
pre-commit run --all-files
```

Hooks delegate to the locked project environment; run `make install` if `uv run` cannot find Ruff.

## Running quality checks

Always use the managed interpreter (`.venv/bin/python`) via Make targets:

```bash
make quality          # verify-environment, structure, lint, mypy, pytest
make validate-all     # milestone validators on tracked evidence
```

Individual targets: `make structure-check`, `make lint`, `make format`, `make type-check`, `make test`.

## Troubleshooting

| Symptom | Likely cause | Action |
| --- | --- | --- |
| Many mypy errors on macOS with system Python 3.12 | Wrong interpreter vs mypy 3.11 target | `uv sync --frozen --extra dev` and use `make quality` |
| `ModuleNotFoundError` after `uv sync` on macOS (Desktop/Documents) | Spotlight marks `.venv` as hidden; Python skips editable `.pth` files | Run `make install` (clears hidden flags on Darwin) or `chflags -R nohidden .venv` |
| `verify-environment` reports unsupported interpreter | Invoking global `python`/`pytest`/`mypy` | Activate `.venv` or run via `make` |
| `uv lock consistency: OUT OF DATE` | `pyproject.toml` changed without re-locking | `uv lock --extra dev`, commit `uv.lock` |
| Missing dev tools | Skipped `--extra dev` | `uv sync --frozen --extra dev` |
| Pytest passes but exits with coverage `DataError` after tests | Nested test subprocess inherited `COVERAGE_PROCESS_START` / `COV_CORE_*` from pytest-cov | Use `tests.subprocess_env.env_without_pytest_cov()` for CLI/`make` subprocesses in tests (see `test_coverage_subprocess_isolation.py`) |

## Updating dependencies safely

1. Edit version constraints in `pyproject.toml` only when justified.
2. Regenerate the lock: `uv lock --extra dev`.
3. Reinstall: `uv sync --frozen --extra dev`.
4. Run `make quality` and `make validate-all`.
5. Document material changes in the relevant milestone or upgrade evidence record.

## Future Python upgrades

A later upgrade milestone should: bump `requires-python` and `.python-version`; update mypy/Ruff targets; refresh `uv.lock` under the new interpreter; run the full test and validator suite on Linux CI; and only then document broader compatibility.
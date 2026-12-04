# UPGRADE-M01 — Baseline Reproducibility and Engineering Correctness

## Scope

Establish a reproducible Python 3.11 development and CI baseline with locked dependencies and local/CI parity. No application domain changes.

## Root cause (environment mismatch)

| Factor | Local failure mode (M00) | CI baseline |
| --- | --- | --- |
| Interpreter | Default Python **3.12.8** | GitHub Actions **3.11** |
| Dependencies | Unpinned `pip install -e ".[dev]"` | Same unpinned install |
| mypy | Global **1.16.1** on 3.12 host | Resolved with 3.11 + mypy **1.20.2** in isolation |

Strict mypy targets Python 3.11. Running mypy under 3.12 with packages whose stubs assume newer syntax produced ~119 errors across 66 files. Fresh Python 3.11 environments with locked dev dependencies passed strict checking on 177 source files.

## Implementation summary

- `requires-python` narrowed to `>=3.11,<3.12`.
- `.python-version` pins managed environments to 3.11.
- `uv.lock` committed; `make install` → `uv sync --frozen --extra dev`.
- `scripts/verify_environment.py` checks interpreter policy and `uv lock --check`.
- Makefile routes all targets through `.venv/bin/python`.
- CI uses `astral-sh/setup-uv` and frozen sync before smoke pipelines.
- Engineering docs: `docs/engineering/development-environment.md`.
- Regression tests: `tests/unit/test_development_environment.py`.

## Acceptance evidence (local fresh Python 3.11.18 via uv)

| Check | Result |
| --- | --- |
| `uv sync --frozen --extra dev` | Pass |
| `uv lock --check` | Pass |
| `make verify-environment` | Pass |
| `make structure-check` | Pass |
| Ruff lint / format | Pass (357 files formatted) |
| Strict mypy | Pass (177 source files) |
| pytest | **168 passed** (~30s) |
| Coverage | **82%** (baseline maintained) |
| `make quality` | Pass |
| `make validate-all` | Pass (~9s) |
| CI-equivalent smoke (ingest-ci → release-ci) | Pass (~21s); outputs under `.generated/ci/` only |

Hosted GitHub Actions: **not executed** (awaiting commit/push and coordinator review).

## UPGRADE-M01A corrections (CONDITIONAL GO remediation)

### Pre-commit toolchain

| Issue | `.pre-commit-config.yaml` pinned Ruff **v0.8.6** while `uv.lock` resolves **0.17.6** |
| Fix | Local hooks run `uv run --frozen ruff check/format` (single authoritative toolchain) |
| Verification | `pre-commit run --all-files` + regression test `test_pre_commit_uses_locked_ruff_via_uv` |

### CI output isolation

| Issue | `ingestion/pipeline.py` hard-coded `reports/data_quality_report.md`; CI ingest overwrote tracked portfolio evidence |
| Fix | `reporting.report_directory` in ingestion YAML (`reports` local, `.generated/ci/reports` for CI); pipeline writes markdown under configured directory |
| Verification | `tests/unit/test_ci_output_isolation.py`; full smoke with `git ls-files` hash equality on `reports/`, `data/`, `outputs/` prefixes |

### M01A acceptance (local)

| Check | Result |
| --- | --- |
| `uv lock --check` | Pass |
| `make verify-environment` | Pass |
| `uvx pre-commit run --all-files` | Pass (ruff check + format via `uv run --frozen`) |
| `make quality` | Pass — **172 passed** (~49s), **82%** coverage, mypy 177 files |
| `make validate-all` | Pass |
| CI-equivalent smoke | Pass (~20s) |
| Portfolio immutability (`git ls-files` under `reports/`, `data/`, `outputs/`) | **186 files** — `git diff` empty after smoke |
| `reports/data_quality_report.md` SHA-1 | Unchanged across smoke (`cffcc71…`) |

Hosted GitHub Actions: **not executed**.

## UPGRADE-M01B — Hosted CI test failure correction

### Hosted failure (run `47424944931`, commit `02c300b`)

Quality job **Test** step: **2 failed, 170 passed** (pytest under `.venv/bin/python` on Ubuntu Python 3.11.18).

| Test | Assertion |
| --- | --- |
| `tests/unit/test_maintenance_pipeline.py::test_cli_works_outside_repository_root` | `subprocess.run(..., check=True)` raised `CalledProcessError` (exit 1) |
| `tests/unit/test_monitoring_pipeline.py::test_cli_works_outside_repository_root` | Same |

Subprocess stderr (both): `ModuleNotFoundError: No module named 'manufacturing_intelligence'` when invoking bare **`python3`** (`/opt/hostedtoolcache/Python/3.11.18/x64/bin/python3`) with `cwd` outside the repository. CI installs the package only in **`.venv`** via `uv sync --frozen --extra dev`; `setup-python`’s `python3` is not the venv interpreter.

Preceding hosted steps (frozen sync, verify-environment, structure, Ruff, strict mypy) **passed**.

### Root cause

`test_cli_works_outside_repository_root` in maintenance and monitoring used hard-coded **`"python3"`**. All other pipeline modules with the same test already use **`sys.executable`** (the pytest / CI managed interpreter).

### Local vs hosted discrepancy

| Environment | Why local M01A saw 172 passed | Why hosted failed |
| --- | --- | --- |
| **macOS dev** | `python3` on PATH often aliases the user venv or a globally editable install; subprocess could resolve `manufacturing_intelligence` | N/A |
| **GitHub Actions Linux** | N/A | `python3` = hostedtoolcache 3.11 without project install; only `.venv/bin/python` has the package |

### Correction

- `tests/unit/test_maintenance_pipeline.py` and `tests/unit/test_monitoring_pipeline.py`: subprocess CLI → `sys.executable` (+ `import sys`).
- Regression: `test_cli_outside_repo_tests_use_managed_interpreter` in `tests/unit/test_development_environment.py` (fails if any `test_cli_works_outside_repository_root` uses `"python3"`).

No coverage threshold changes, no error suppression, no dependency or domain changes.

### M01B acceptance (local, Python 3.11.18 via uv)

| Check | Result |
| --- | --- |
| `uv lock --check` | Pass |
| `make verify-environment` | Pass |
| `make quality` | Pass — **173 passed** (~29s), **82%** coverage, mypy 177 files |
| `make validate-all` | Pass |
| CI-equivalent smoke (ingest-ci → release-ci) | Pass (~14s); outputs under `.generated/ci/` only |
| Portfolio immutability (`git diff` under `reports/`, `data/`, `outputs/`) | **188** tracked paths — empty diff after smoke |
| `reports/data_quality_report.md` | Restored to committed baseline; unchanged by smoke |
| `git diff --check` | Pass (on staged test + evidence paths) |
| Linux Docker reproduction | **Not run** — Docker CLI present but daemon not running on host |

### Hosted re-run

Awaiting commit/push and coordinator approval (no push in M01B pass).

## Exclusions honoured

No UPGRADE-M02+ work, no domain contract changes, no commit/push in this milestone implementation pass.
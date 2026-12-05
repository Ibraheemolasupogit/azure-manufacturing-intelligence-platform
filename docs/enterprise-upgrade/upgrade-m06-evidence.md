# UPGRADE-M06 evidence — industrial streaming and medallion data products

**Authorised baseline:** `25e83a8` (coordinator brief). **Mode:** local implementation — **no commit/push.**

_Last updated: UPGRADE-M06D coverage aggregation remediation (awaiting coordinator approval)._

## 1. Implementation summary

| Area | Status | Location |
| --- | --- | --- |
| Event envelope `1.0.0` | Implemented | `contract.py`, `data/contracts/industrial_streaming_event_contract.v1.json` |
| Streaming simulator | Implemented | `simulator.py`, `sources.py` |
| Bronze append-only | Implemented | `bronze/raw_deliveries.jsonl` |
| Silver validation/dedup/quarantine | Implemented | `silver.py` |
| Gold curated products | Implemented | `gold.py` |
| Checkpoint / resume | Implemented | `checkpoint.py`, `pipeline.py --resume` |
| M06B resume binding (sources + replay + contract) | Implemented | `recovery.py` fingerprints on checkpoint |
| Observability + reconciliation | Implemented | `observability/streaming_observability.json` |
| Manifests + lineage | Implemented | `streaming_medallion_manifest.json` |
| M05 telemetry compatibility | Implemented | `gold/observable_telemetry.jsonl` |
| CI profile | Implemented | `make industrial-streaming-ci` |

## 2. Delivery guarantees (actual)

- **Simulator → bronze:** at-least-once (duplicates retained).
- **Silver:** deterministic identical dedup; conflicting `event_id` → quarantine `CONFLICTING_EVENT_ID`; invalid checksum → `CONTRACT_INVALID`; late beyond threshold → `LATE_ARRIVAL` when policy is `quarantine`.
- **Gold:** deterministic function of silver accepted records.
- **Not claimed:** distributed exactly-once, Event Hubs, or Stream Analytics runtime.

## 3. Execution profiles

| Profile | Config | Output |
| --- | --- | --- |
| CI smoke | `industrial_streaming_ci.yaml` | `.generated/ci/streaming` |
| Local demo | `industrial_streaming_local.yaml` | `.generated/streaming` |
| Fault injection | `industrial_streaming_fault_injection.yaml` | `.generated/streaming_fault_injection` |

Prerequisite for CI telemetry source: `make generate-fault-ci`.

## 4. UPGRADE-M06A — recovery and assurance (local)

### Persistence ordering

Documented in `recovery.persistence_ordering_documentation()`:

1. Bronze append per micro-batch (`flush` + `fsync`)
2. Checkpoint advance (atomic replace; `bronze_checksum` + arrival count)
3. Silver materialisation (full bronze replay)
4. Gold materialisation
5. Observability + medallion manifest

### Recovery defects remediated (M06A)

| Issue | Remediation |
| --- | --- |
| Overwrite run reused stale in-memory checkpoint → skipped bronze batches | Reorder pipeline: delete output before loading checkpoint; load checkpoint only when `--resume` |
| Resume without config alignment | Checkpoint stores `profile_version` + `simulator_replay_seed`; `assert_resume_compatible` |
| Partial bronze JSON lines | `read_bronze_records_validated` flags truncated lines |
| Checkpoint ahead of durable bronze | `validate_bronze_checkpoint_alignment` compares arrival count + file checksum |

### Integrated assurance profile (`industrial_streaming_m06a_assurance.yaml`)

| Terminal disposition (bronze=32) | Count |
| --- | ---: |
| Silver accepted | 23 |
| Identical duplicates | 4 |
| Conflicting event IDs | 1 |
| Other quarantined (contract/domain/late) | 4 |
| **Balanced** | yes |

Gold products: telemetry **12** rows, production summary **≥1**, quality summary **≥1**.

### Replay comparison

Uninterrupted vs interrupted+resumed runs match `canonical_silver_accepted_checksum` and `canonical_gold_checksum` (tests in `test_m06a_streaming_recovery_assurance.py`).

## 4b. UPGRADE-M06B — resume compatibility and crash-window assurance

### Checkpoint bindings (actual)

Each durable checkpoint advance records:

| Field | Purpose |
| --- | --- |
| `profile_version` | Config profile identity |
| `simulator_replay_seed` | Deterministic delivery plan seed |
| `streaming_event_contract_version` | Event envelope contract (`1.0.0`) |
| `source_inputs_fingerprint` | SHA-256 of governed telemetry/production/quality source bytes + row limits |
| `material_replay_config_fingerprint` | Digest of simulator fractions, batch size, lateness offsets |
| `bronze_checksum` + `last_bronze_arrival_sequence` | Durable bronze alignment |

`assert_resume_compatible` rejects resume on any mismatch or bronze/checkpoint skew.

### Crash-window guarantees (actual)

| Window | Behaviour |
| --- | --- |
| After bronze `fsync`, before checkpoint replace | **Fail-closed** on `--resume` (`validate_bronze_checkpoint_alignment`); operator procedure in `bronze_ahead_of_checkpoint_recovery_procedure()` |
| After checkpoint, before silver/gold (simulated interrupt) | **Safe resume**; remaining batches append; full silver/gold regenerate; canonical checksums match uninterrupted run |
| Partial silver/gold on interrupt | Observability `replay_outcome=interrupted`; `validate-existing-run` rejects until `replay_outcome=completed` and `interrupted=false` |

**Not claimed:** distributed transactions, automatic bronze tail repair, incremental silver.

### UPGRADE-M06C — historical evidence isolation (pytest drift fix)

| Item | Detail |
| --- | --- |
| **Offending path** | `tests/unit/test_ingestion_pipeline.py::test_cli_works_outside_repository_root` |
| **Mechanism** | Subprocess CLI used repo `configs/ingestion.yaml` (`report_directory: reports/`) and only overrode `--output-directory`; markdown report still written to tracked `reports/data_quality_report.md` (new ingestion run ID). |
| **Permanent fix** | `write_isolated_cli_ingestion_config()` — absolute `data/raw` input, tmp `interim` + tmp `reports`; CLI test uses that config only. |
| **Regression** | `test_ci_output_isolation.py::test_ingestion_cli_outside_repo_preserves_tracked_data_quality_report` |
| **Historical smoke** | `test_historical_checksum_stable_across_ci_smoke_sequence` — preflight **asserts** catalogue hash (no skip); failure fails acceptance. |

Catalogue marker: `reports/data_quality_report.md` SHA-256 `f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e`.

Portfolio aggregate (189 tracked paths under `reports/`, `data/`, `outputs/`): `909c3f7a99d92ab8fef3565ddf115dd0315241639be8cb38544f5558eb168dfc` at baseline `25e83a8`.

**Still intentional (not defects):** `make ingest` / `test_local_ingest_invalidates_validate_genai_until_portfolio_restored` demonstrate local portfolio refresh with `git checkout` restore in `finally`.

### UPGRADE-M06D — coverage aggregation remediation (pytest-cov subprocess isolation)

| Item | Detail |
| --- | --- |
| **Hosted failure** | CI run **47480626327** on baseline `ef2bba9` — all **262** tests passed; pytest exited during coverage finalisation with `coverage.exceptions.DataError: Can't combine statement coverage data with branch data`. |
| **Root cause** | `pyproject.toml` enables `branch = true` and pytest `addopts` use `--cov`. pytest-cov injects `COVERAGE_PROCESS_START` and `COV_CORE_*` into the parent process. Tests that spawned nested Python or `make` subprocesses with `env=os.environ.copy()` without stripping those variables caused child interpreters to write parallel `.coverage.*` databases using statement-only subprocess tracing, incompatible with the parent branch-coverage database. |
| **Offending paths** | `test_ci_output_isolation.py::test_ingestion_cli_outside_repo_preserves_tracked_data_quality_report` (regression from M06C); `test_m06a_streaming_recovery_assurance.py::test_historical_checksum_stable_across_ci_smoke_sequence` (`make` / Python smoke chain); `test_m05a_evaluation_assurance.py::test_validate_all_does_not_mutate_tracked_data_quality_report`; and other CLI-outside-repo tests with incomplete env stripping. |
| **Permanent fix** | Shared `tests/subprocess_env.env_without_pytest_cov()` strips all `COVERAGE*` / `COV_CORE*` keys; all nested CLI and CI-smoke subprocess invocations pass this environment. Branch coverage policy unchanged; no threshold or gate weakening. |
| **Regression** | `tests/unit/test_coverage_subprocess_isolation.py` — asserts injection stripping and that an isolated ingestion CLI subprocess does not create new `.coverage.*` files under `--cov`. |

### Performance (in-process Python, M06A corrected)

| Metric | CI profile |
| --- | --- |
| Bronze bytes | 42,436 |
| Bronze deliveries | 29 |
| Elapsed | ~9.3 ms |
| Peak RSS | **~67.2 MiB** (`resource.getrusage`; includes interpreter + pandas/numpy) |
| Prior ~1.6 MB note | **Shell `time -l` on `make` wrapper** — not representative of Python workload |

Script: `scripts/measure_m06_streaming_performance.py`.

## 5. Validation record (local)

| Gate | Result |
| --- | --- |
| `make quality` (lint/type-check; pytest **265** passed, 0 skipped; branch coverage aggregates cleanly) | PASS (M06D) |
| `make verify-environment` | PASS |
| `uv lock --check` | PASS |
| `git diff --check` | PASS |
| CI smoke chain | `generate-fault-ci` → `anomaly-evaluation-ci` → `industrial-streaming-ci` — PASS |
| `make validate-industrial-streaming-ci` | PASS |
| `make validate-all` | PASS (post M06C, clean portfolio) |
| Historical evidence PRE/POST validation | Aggregate `909c3f7a…` unchanged; `git diff reports data outputs` empty |

### CI streaming observability snapshot

| Metric | Value |
| --- | --- |
| Events planned / bronze received | 29 |
| Silver accepted | 24 |
| Silver quarantined | 1 |
| Duplicate deliveries (silver) | 4 |
| Gold telemetry rows | 24 |
| Measured processing time | ~4 ms (instantaneous replay profile) |

## 6. Limitations

- Replay rate config is accepted but CI uses instantaneous delivery (`replay_rate_events_per_second: 0`).
- OEE (M07) not implemented.
- No live Azure deployment.
- Local checkpoint is a single JSON file, not a replicated log.

- Crash mid-batch without fsync could still leave partial last line; detected on read, not auto-repaired.
- Silver/gold regenerated from full bronze on each pipeline completion (not incremental).
- Resume requires unchanged governed sources and material replay configuration (M06B fingerprints).

## 7. Local verdict (M06D)

**Local GO** for UPGRADE-M06/M06A/M06B/M06C/M06D coordinator acceptance — streaming assurance complete; pytest coverage aggregation succeeds on hosted-equivalent `.venv/bin/python -m pytest`; historical evidence stable across full pytest, `validate-all`, and CI smoke (M04–M06) with PRE=POST portfolio checksum.
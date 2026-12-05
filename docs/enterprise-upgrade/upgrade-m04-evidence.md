# UPGRADE-M04 evidence — Synthetic fault injection and failure entities

| Field | Value |
| --- | --- |
| Milestone | UPGRADE-M04 (Brief M03, master brief §16) |
| Baseline | `7a0dfc1` (coordinator accepted) |
| Mode | Implementation + **M04A assurance** complete locally — **no commit/push** |
| CR-2 | Approved — `decisions/cr-2-data-regeneration-policy.md` |

## Scope delivered

- Deterministic fault scenario engine extending `data_generation` catalog.
- Materialised fault, failure, maintenance, reliability, label, and instrumented telemetry datasets under `.generated/`.
- Manifests, checksums, lineage, contract validation, Makefile CI/local targets, focused tests, documentation.

## Generated results (local extended profile — post M04A semantics)

Demonstration profile only (`make generate-fault-local`, seed `2026120402`):

| Metric | Value |
| --- | ---: |
| Assets (machines) | 12 |
| Telemetry records | 1344 |
| Fault observations | 7 |
| Failure events | 3 |
| Maintenance events | 4 |
| **Healthy** (no fault, no failure) | **5** |
| **Faulty, not failed** | **4** |
| **Failed** | **3** |
| Right-censored reliability rows | 9 (= healthy + faulty non-failed) |
| Uncensored reliability rows | 3 (= failed) |
| Missing measurements | 0 |

Fault category distribution: overheating (2), gradual_degradation, abrupt_fault, abnormal_vibration, sensor_drift, intermittent_fault (1 each).

## CI smoke profile

`make generate-fault-ci` → `.generated/ci/fault/raw/`:

| Metric | Value |
| --- | ---: |
| Assets | 2 |
| Telemetry | 36 |
| Failures | 1 |
| Right-censored | 1 |

Hosted CI (`.github/workflows/ci.yml`) runs `make generate-fault-ci` and `generate_fault_scenarios.py --validate-existing --output-dir .generated/ci/fault/raw` before `make ingest-ci`.

## Contract validation

- `validate_fault_datasets` — referential integrity, logical dataclass construction, telemetry ordering, censoring consistency.
- `validate_fault_generation_run` — manifest SHA-256 reconciliation.
- Historical `data/raw/generation_manifest.json` — unchanged checksums.

## Reproducibility

- `test_same_seed_is_deterministic` — byte-identical outputs across runs.
- `test_different_seed_changes_checksum` — seed sensitivity confirmed.

## Simulation limitations

- Engineering-inspired latent health model; not equipment-specific physics.
- Portfolio sensors limited to vibration and temperature on instrumented telemetry.
- Intermittent trajectories may not always produce failures within short CI windows.
- 12-asset local profile is for pipeline demonstration, not model-training benchmark scale.
- No predictive models, streaming ingestion, or cloud resources in this milestone.

## Validation executed (local)

| Check | Result |
| --- | --- |
| `pytest tests/unit/test_fault_simulation.py tests/unit/test_label_temporal.py` | Pass (**29** focused) |
| `make quality` | Pass (**218** tests, **83%** coverage post-M04C) |
| `make validate-all` | Pass when tracked portfolio matches frozen GenAI catalogue (see M04C) |
| CI-equivalent smoke (`generate-fault-ci`, `generate-data-ci`, `ingest-ci`) | Pass |
| Portfolio SHA-256 | `data/raw/generation_manifest.json` `0c449c26…`; `reports/data_quality_report.md` `f1b42ca4…` (unchanged after restore) |

## UPGRADE-M04A — Statistical and engineering assurance

### Acceptance results

| Area | Result |
| --- | --- |
| Asset disposition semantics | **Pass** (corrected — see below) |
| Temporal / label integrity | **Pass** after defect fix |
| Eight scenario trajectories | **Pass** (`round_robin` acceptance config + test) |
| Telemetry vs ground truth | **Pass** |
| CI fault generation | **Pass** (workflow steps added) |
| Historical evidence | **Pass** (tracked paths unchanged when using CI targets) |

### Corrected statistical semantics

**Defect:** `healthy_asset_count` previously treated every non-failed asset as healthy, overstating health (e.g. 9 vs **5** on the 12-asset profile).

**Fix:** `semantics.compute_asset_dispositions` partitions machines into disjoint **healthy**, **faulty_non_failed**, and **failed** counts; manifest statistics reconcile with reliability censored/uncensored rows (`reconcile_disposition_counts`).

### Scenario coverage

- Production: `weighted_random` assignment via `configs/synthetic_fault_*.yaml`.
- Acceptance: `configs/synthetic_fault_scenario_coverage.yaml` with `assignment_strategy: round_robin` and 8 machines — `test_all_eight_trajectories_exercised_under_round_robin` asserts `trajectory_assignments` covers all `TRAJECTORY_KEYS`.

### Temporal and label integrity (M04A)

**Defect:** `failure_occurred_in_horizon` was true on pre-failure readings for assets that eventually fail (horizon-level leakage into point labels).

**M04A fix:** Flag true only when `observation_time >= event_time`; RUL/TTF populated only before failure; censored rows omit `event_time`/RUL/TTF.

### UPGRADE-M04B — Temporal label semantics correction

**Root cause:** The field name `failure_occurred_in_horizon` and M04A wording still implied a **prospective prediction-horizon target**, while the implementation correctly gated on `prediction_time >= event_time` — i.e. **failure already observed** at scoring time, not failure in `(prediction_time, prediction_time + H]`.

**Correction:**

| Item | Action |
| --- | --- |
| Observed vs prospective | Rename to `failure_observed_by_prediction_time`; document prospective horizon labels as **M05/M10** scope |
| `label_available_time` | Window-censored negatives use simulation window end; TTF/RUL and observed failure use `event_time` |
| Censoring | Pre-failure rows on failing assets are not treated as horizon-negative; mid-window censored negatives deferred via `label_available_time` |
| Logic | Centralised in `label_temporal.derive_point_label_temporal_semantics` with focused boundary tests |

**Validation (M04B):** TTF/RUL and observed-failure rows require `label_available_time >= event_time`; observed failure may set `label_available_time` before `observation_time`.

### UPGRADE-M04C — Resolve `validate-all` GenAI catalogue blocker

**Symptom (M04B):** `make validate-all` → `GENAI_CATALOGUE_HASH_MISMATCH: EVID-006-ingestion-markdown_report`.

**Root cause (confirmed, not pre-existing regression):** `validate-genai` (`genai.existing_run.validate_existing_run`) loads `outputs/genai/evidence_catalog.json` from the last `make genai` run and checks every referenced file’s live SHA-256. **`make ingest`** (local `configs/ingestion.yaml`) rewrites tracked `reports/data_quality_report.md` and `data/interim/_metadata/` (new ingestion run IDs). M04/M04A/M04B code did not change this contract. Baseline **`7a0dfc1`** passes `validate-genai` on an unchanged portfolio. M04B failed after **execution ordering** — local ingest or stale portfolio drift before validation — not from fault-simulation changes.

| Field | Value |
| --- | --- |
| Evidence ID | `EVID-006-ingestion-markdown_report` |
| Catalogue path | `outputs/genai/evidence_catalog.json` |
| Manifest path | `outputs/genai/genai-manifest.json` |
| Watched file | `reports/data_quality_report.md` |
| Expected SHA-256 | `f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e` |
| Drifted SHA-256 (after `make ingest`) | `144592966fa9fc44a88e42bc67202da09f6c587735afe283e2a0a82ae98c7372` |
| Validation command | `make validate-genai` → `manufacturing_intelligence.genai --validate-existing-run` |
| Failure condition | `validate_catalogue_references`: `sha256_file(path) != item['sha256']` |

**Correction (minimal):**

- Enriched `GENAI_CATALOGUE_HASH_MISMATCH` with `expected` / `actual` hashes, path, and remediation (`make ingest-ci` for automation; restore tracked portfolio before `make validate-all`).
- Regression tests in `test_ci_output_isolation.py` (portfolio drift detection, M04 CI smoke + `validate-genai`, local ingest isolation).
- Makefile comment on `validate-all` prerequisites.

**Historical evidence:** Restore with `git checkout -- reports/ data/interim/_metadata` after accidental `make ingest`; **do not** update catalogue hashes to match drift.

### Dataset scalability (assessment only)

- **Configuration** scales via `entities.*` and date range; no fixed asset cap.
- **Generator** builds in-memory record lists — practical limit is RAM (~O(assets × days × readings × sensors)).
- **Catalog** uses existing M2 `build_catalog` — same plant/line/machine ID rules as ingestion.
- **Recommended M05/M10 strategy:** keep CR-2 `.generated/` profiles; add a `fault_training` profile (e.g. 50–200 assets, 90–180 days) generated in CI nightly or local-only; join labels with `label_available_time`; do not promote to `data/raw/` without coordinator approval.

### CI integration

Added to `.github/workflows/ci.yml` after unit tests:

1. `make generate-fault-ci`
2. `scripts/generate_fault_scenarios.py --validate-existing --output-dir .generated/ci/fault/raw`

### Historical evidence isolation

| File | SHA-256 (post M04A) |
| --- | --- |
| `data/raw/generation_manifest.json` | `0c449c26e4e919847a76b4e31e3ec2ab5dc603fc95e4dd01e1a9d5a5dbcd90e0` |
| `reports/data_quality_report.md` | `f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e` |

**Transient report mutation (root cause):** `make ingest` with `configs/ingestion.yaml` (`reporting.report_directory: reports`) rewrites tracked `reports/data_quality_report.md` when `--overwrite` is used. This is **intended** for local portfolio refresh. **CI uses `make ingest-ci`** → `.generated/ci/reports/` (see `test_ci_output_isolation.py`). Not an isolation defect; regression test `test_portfolio_report_mutation_is_local_ingest_not_ci` documents the boundary.

### Defects corrected (M04A / M04B)

1. Healthy vs faulty asset statistics (M04A).
2. Observed-failure vs prospective-horizon naming and availability (M04A partial, M04B).
3. Missing hosted CI fault smoke (M04A).
4. Censored-row and `label_available_time` validation (M04A; extended M04B).
5. M04C — GenAI catalogue drift diagnosis and acceptance regression tests (not a validation weakening).

### RTM reconciliation (Brief M02 / M03)

Both remain **PARTIAL** — domain contracts and fault engine are delivered under `.generated/`; tracked raw merge, full synthetic ecosystem breadth, and training-scale datasets are not claimed complete.

## Verdict

**Local GO** for coordinator review (M04 + M04A + M04B + M04C). **No commit/push.** Await approval before M05.
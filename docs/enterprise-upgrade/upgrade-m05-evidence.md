# UPGRADE-M05 evidence — leakage-safe features and industrial anomaly detection

| Field | Value |
| --- | --- |
| Baseline commit | `60759c2` |
| Profile | Local implementation + CI smoke |
| Mode | No commit/push (coordinator gate) |

## 1. Baseline defects confirmed (pre-M05)

| Defect | Location | Evidence |
| --- | --- | --- |
| IF fit+score on same partition | `maintenance/anomalies.py`, `quality/anomalies.py` | `model.fit(group_features)` then `decision_function` on identical rows; status `retrospective_batch_diagnostic` |
| No chronological train/calibration/eval for IF | Hist M6/M7 pipelines | Single-pass batch scoring |
| Duplicated per-domain feature logic | Maintenance degradation vs forecasting features | No shared industrial feature module |
| Operational vs diagnostic not separated in enterprise path | Charter TD-1 | RTM M13 PARTIAL |

**Not defective (already causal):** maintenance/quality robust z-score (expanding history before append); maintenance degradation rolling features.

## 2. Deliverables

- Shared module: `manufacturing_intelligence.features`
- Operational + batch diagnostic baselines: `manufacturing_intelligence.industrial_anomaly`
- Configs: `configs/anomaly_evaluation_*.yaml`, `configs/synthetic_fault_anomaly_eval.yaml`
- Docs: `docs/engineering/industrial-feature-platform.md`, `docs/engineering/industrial-anomaly-evaluation.md`, `docs/trade-offs/td-1-isolation-forest-in-sample.md`
- Tests: `tests/unit/test_m05_leakage_and_anomaly.py`
- CI: `make anomaly-evaluation-ci` after `make generate-fault-ci`

## 3. TD-1 remediation

| Item | Status |
| --- | --- |
| Operational IF train/calibration/eval | **Implemented** |
| Historical M6/M7 interfaces preserved | **Verified** (`test_maintenance_compatibility_unchanged_batch_status`) |
| Batch diagnostic explicitly labelled | **Implemented** |

## 4. Leakage tests

See `tests/unit/test_m05_leakage_and_anomaly.py`:

- Future-row perturbation invariant for features and fixed-model scores
- Cross-asset rolling isolation
- Ground-truth column guard
- Evaluation partition not used for training
- Deterministic robust z reruns
- Operational vs batch_diagnostic distinction

## 5. Dataset strategy (CR-2)

- No tracked `data/raw/` mutation
- CI uses `.generated/ci/fault/raw` (existing M04 CI profile)
- Local extended eval profile: `configs/synthetic_fault_anomaly_eval.yaml` → `.generated/fault/anomaly_eval/raw`
- Deterministic seeds and manifests per M04 engine

**Statistical adequacy:** scenario-coverage profile supports engineering/leakage acceptance only; not production significance.

## 6. Validation record

| Check | Result |
| --- | --- |
| `make quality` | PASS — **228** tests, **83%** coverage |
| `make validate-all` | PASS after restoring tracked `reports/data_quality_report.md` (local drift; use `make ingest-ci` in automation) |
| `make generate-fault-ci` + `anomaly-evaluation-ci` + `validate-anomaly-evaluation-ci` | PASS — 12 eval rows; class support insufficient for F1/PR-AUC on CI slice (documented in report) |
| `make generate-fault-anomaly-eval` + local evaluation | PASS — 84 eval rows; metrics in `.generated/anomaly/anomaly_evaluation_report.json` |
| `uv lock --check` | PASS |
| `git diff --check` | PASS |
| `git diff -- reports/ data/ outputs/` | Empty (tracked portfolio intact) |

## 7. Limitations

- No prospective failure prediction or RUL models (out of scope)
- PR-AUC and per-scenario metrics depend on class support; omitted when insufficient
- Unseen-asset holdout configured in local profile only; CI uses known-asset eval (`unseen_asset_fraction: 0`)

---

## UPGRADE-M05A — Evaluation and leakage assurance

### Root cause (confirmed)

M05 initially gated metrics on `label_available_time <= observation_time`. That field follows **M04 survival/TTF/censoring** semantics (`label_temporal.py`): window-censored rows mature at `observation_window_end`; pre-failure rows on failing assets use `event_time`. **`is_anomalous` is a contemporaneous simulated regime** (`engine._build_label_row`) and was incorrectly filtered by survival availability — collapsing eligibility to **14/84** rows with **zero negatives** in the pre-M05A local run.

M04 contracts were **not** weakened; evaluation uses a separate **`anomaly_label_matured`** policy (`industrial_anomaly/label_maturity.py`).

### Corrected semantics

| Layer | Rule |
| --- | --- |
| Features / fit / calibration / scoring | Unchanged; labels joined **after** scores are frozen |
| Anomaly metrics eligibility | `evaluation_cutoff` (default: simulation window end); regime labels mature at `observation_time`; censored negatives mature when `cutoff >= observation_window_end` |
| Survival fields (future) | Continue to use M04 `label_available_time` |

### Attrition (M05A profile, before → after)

| Metric | Pre-M05A (local 7-day profile) | Post-M05A (`synthetic_fault_anomaly_eval_m05a`) |
| --- | --- | --- |
| Operational scores | 84 | **224** |
| Legacy survival-eligible | 14 | 56 |
| Anomaly-matured eligible | 14 (all positive) | **224** |
| Class negatives / positives | 0 / 14 | **56 / 168** |
| Independent assets | 6 | **8** |

### M05A evaluation metrics (`.generated/anomaly_m05a/`)

**Combined rule:** `robust_zscore_anomaly_flag OR isolation_forest_anomaly_flag` (batch diagnostic excluded).

| Model | TP | FP | TN | FN | Precision | Recall | F1 | FPR | PR-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Combined | 17 | 10 | 46 | 151 | 0.63 | 0.10 | 0.17 | 0.18 | 0.75* |
| Robust z | (see report) | | | | | | | | |
| Isolation Forest | (see report) | | | | | | | | |

\*PR-AUC on combined uses `robust_zscore_abs` as score proxy per `evaluation.py`.

**Not production statistical adequacy** — synthetic, scenario-separated assets, retrospective cutoff.

### CI slice post-M05A

12 scored rows; **6 positive / 6 negative**; `class_support_sufficient: true` for aggregate metrics (see `.generated/ci/anomaly/`).

### Leakage / TD-1 tests

`tests/unit/test_m05a_evaluation_assurance.py` — maturity vs survival rule, immature censored exclusion, frozen scores under label perturbation, batch vs combined, portfolio checksum stable under `validate-all`.

### Historical output isolation (task 8)

| Finding | Detail |
| --- | --- |
| Mutating command | **`make ingest`** with `configs/ingestion.yaml` (`reporting.report_directory: reports/`) |
| Non-mutating | **`make validate-all`** — SHA-256 of `reports/data_quality_report.md` unchanged across run (`test_validate_all_does_not_mutate_tracked_data_quality_report`) |
| CI boundary | `make ingest-ci` → `.generated/ci/reports/` (existing `test_ingestion_ci_run_preserves_tracked_data_quality_report`) |
| `validate-genai` failure | Catalogue expects baseline hash `f1b42ca4…`; local file may read `14459296…` if portfolio was previously ingested — **ordering/drift**, not M05A code |

### M05A validation

| Check | Result |
| --- | --- |
| `make quality` | PASS — **236** tests, **84%** coverage |
| M05A profile smoke | `make generate-fault-anomaly-eval-m05a` + `make anomaly-evaluation-m05a` ~**2.1s** (672 telemetry rows) |
| CI smoke | `generate-fault-ci` + `anomaly-evaluation-ci` PASS |
| Unseen-asset generalisation | **Supported, not validated** (`unseen_asset_fraction: 0`) |

---

## UPGRADE-M05B — Final acceptance closure (local)

| Field | Value |
| --- | --- |
| Profile | Acceptance gate only (no code changes, no historical regeneration) |
| Mode | No commit/push — awaiting coordinator approval |

### Portfolio drift triage (`reports/data_quality_report.md`)

| Check | Result |
| --- | --- |
| Diff scope | **Single field only** — ingestion run ID `INGEST-da9a11a67abc6a18` → `INGEST-175d9bf0dc8ff8ed` |
| Intended M05 work? | **No** — matches M04C `make ingest` portfolio refresh (`14459296…` drift hash) |
| Remediation | `git restore reports/data_quality_report.md` (and `data/interim/_metadata` when needed) |
| Post-restore SHA-256 | `f1b42ca4abfc62af7de59d9e296b50a1266e163689d5616fc0c3b067a6085c9e` |

### Historical evidence checksums (tracked `data/`, `reports/`, `outputs/`)

| Phase | Files hashed | Result |
| --- | ---: | --- |
| Pre-`make validate-all` | **189** | Baseline portfolio (incl. `data/raw/generation_manifest.json` `0c449c26…`) |
| Post-`make validate-all` | **189** | **Identical** — `validate-all` did not mutate tracked portfolio |

### Validation record (M05B)

| Check | Result |
| --- | --- |
| `make verify-environment` | PASS (macOS: `chflags -R nohidden .venv` before subprocess-heavy targets) |
| `uv lock --check` | PASS |
| `git diff --check` | PASS |
| `make quality` | PASS — **236** tests, **83%** line coverage |
| `make validate-all` | PASS (incl. `validate-genai` on restored catalogue hash) |
| CI-equivalent smoke (workflow parity incl. M04 fault + M05 anomaly) | PASS |
| `git diff -- reports/ data/ outputs/` | **Empty** (tracked portfolio intact) |

### Metrics reconciliation (evidence vs live `.generated/`)

M05A profile report (`.generated/anomaly_m05a/anomaly_evaluation_report.json`, 2026-12-05 local run):

| Model | TP | FP | TN | FN | Precision | Recall | F1 | FPR | PR-AUC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `combined_operational` | 17 | 10 | 46 | 151 | 0.63 | 0.10 | 0.17 | 0.18 | **0.748** |

- Confusion matrix in § UPGRADE-M05A matches generated JSON **exactly**.
- Positive class prevalence on eval slice: **168 / 224 = 0.75**; PR-AUC **≈ 0.75** — near prevalence reference, not evidence of strong ranking skill.
- **Recall remains weak** (≈10% on combined operational rule).

### Acceptance limitations (explicit)

| Topic | Position |
| --- | --- |
| Statistical adequacy | **Eight** synthetic assets — engineering/leakage acceptance only; **not** production significance |
| Unseen-asset generalisation | **Unvalidated** (`unseen_asset_fraction: 0` in CI and M05A assurance profile) |
| TD-1 | **Remediated** for operational IF train/calibration/eval; historical M6/M7 **batch diagnostic** paths retained and tested |
| Model utility | Weak recall; PR-AUC tracks positive prevalence — do not over-interpret detection quality |

### M05B verdict

**Local GO** for coordinator sign-off on UPGRADE-M05/M05A implementation — subject to hosted CI parity on merge. **NO-GO** for UPGRADE-M06 until coordinator acceptance is recorded.
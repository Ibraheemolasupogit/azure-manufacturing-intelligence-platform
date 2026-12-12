# UPGRADE-M08 evidence — industrial EDA and statistical framework

**Authorised baseline:** `41b31798` (hosted CI **48940023640** SUCCESS).
**Assurance:** **M08A** + **M08B** + metadata correction (`batch_id_uniqueness_implies_independence: false`). **Mode:** local — **no commit/push.**

## M08B blockers resolved

| Blocker | Resolution |
| --- | --- |
| Study D pooled `cycle_time` vs `measured_value` correlation (p≈0.92 across mixed metrics) | Pooled correlation **removed**; stratified per `quality_metric` at machine level with inferential p-values **suppressed** |
| Study B pooled mean **20.28** treated as comparable | `reportable_mean: null`, `cross_metric_mean_valid: false`; pooled CI `point_estimate: null` |
| Per-metric CIs used unique batch counts (56) as independent units | **Machine-level** units (**2** machines / metric); CIs **suppressed** (`insufficient_independent_units` / pseudoreplication) |
| Stale `.generated/ci` artefacts | Hosted CI **`rm -rf .generated/ci`** before pipeline; `make industrial-eda-ci-smoke` rebuilds isolated CI outputs |

## Independent sample counts (CI profile, post-M08B)

| Study | Unit | Independent | Observations | Inferential |
| --- | --- | --- | --- | --- |
| A | `machine_id` | 6 | 168 events | Machine mean CI valid; event/plant tests suppressed |
| B (per metric) | `machine_id` | **2** | **56** inspections | Mean CIs **suppressed**; descriptive machine means only |
| C | `machine_id` | 2 | 36 readings | Suppressed (M08A) |
| D (per metric) | `machine_id_qual` | **2** | **56** joined rows | Machine aggregates descriptive; correlation p-values **null** (`insufficient_pairs`) |
| D pooled cross-metric | — | — | 168 join rows | **Suppressed** |

## Study B/D corrected results (synthetic portfolio)

**Study B**

- Pooled mean **not reportable** (`incompatible_measurement_characteristics`).
- Per-metric machine descriptive means (example): `diameter_mm` **≈9.95**, `torque_nm` **≈50.09** (2 machines each).
- Per-metric mean CIs: **all bounds null** (2 independent machines < 3).
- Correlation pairs: Pearson/Spearman **r** may appear as descriptive where defined; **all p-values null** with `inferential_status: suppressed` where applicable.

**Study D**

- `cycle_time_vs_measured_value_pooled`: **suppressed**, pearson/spearman **null** (no p≈0.92 claim).
- Per-metric machine-level tables include specification limits; correlation at **pairwise_n=2**, **insufficient_pairs**, **no p-values**.

## CI dependency assurance

| Step | Consumes |
| --- | --- |
| `quality-analytics-ci` | Tracked `data/interim/accepted/quality_checks.csv`, `production_events.jsonl`, `data/interim/_metadata/*` — **not** `.generated/ci/interim` from `ingest-ci` |
| `industrial-eda-ci` | Same tracked interim + `.generated/ci/quality/` (SPC reuse) + fault/KPI CI outputs |
| Hosted CI order | Reset `.generated/ci` → fault → … → KPI → **quality** → **EDA** → **ingest-ci** → downstream |

`ingest-ci` remains required for forecast/inventory CI sandboxes; it is not an upstream prerequisite for quality/EDA inputs on the current configs.

## Validation (post-M08B)

| Gate | Result |
| --- | --- |
| Focused M08 tests | **21** passed, **0** skipped |
| Full pytest (post-metadata fix) | **299** passed, **0** skipped |
| Coverage | **82%** |
| `make quality` / `make validate-all` | PASS |
| Fresh `rm -rf .generated/ci` + `make industrial-eda-ci-smoke` | PASS |
| `make verify-environment` / `uv lock --check` / `git diff --check` | PASS |
| Historical PRE=POST | `data_quality_report.md` `f1b42ca4…`; `production_events.jsonl` `d0801444…`; `git diff reports data outputs` empty |

## Local verdict

**LOCAL GO** for UPGRADE-M08 coordinator review after **M08B**.
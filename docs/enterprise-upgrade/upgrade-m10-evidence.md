# UPGRADE-M10 evidence — validated industrial failure-risk models

**Accepted prerequisite baseline:** `96d31bf882670976e9e8436efe53c16861e9a728` (M09/M09A; hosted CI **49073144653** SUCCESS).
**Mode:** local — **no commit/push.**

## Governance recovery

| Field | Value |
| --- | --- |
| HEAD at implementation | `96d31bf` |
| M09/M09A acceptance | Commit **96d31bf**, CI **49073144653** SUCCESS |
| M10A assurance date | 2026-12-16 |

## Deliverables

| Artefact | Location |
| --- | --- |
| Package | `manufacturing_intelligence.industrial_failure_risk` |
| CI config | `configs/failure_risk_ci.yaml` |
| Eval config (12-machine M09 cohort) | `configs/failure_risk_local.yaml` |
| M10A predictive eval (data + scoring) | `configs/synthetic_fault_failure_risk_m10a.yaml`, `configs/failure_risk_m10a_eval.yaml` |
| Engineering | `docs/engineering/industrial-failure-risk-modeling.md` |
| Trade-off | `docs/trade-offs/td-m10-failure-prediction-validity.md` |
| Tests | `tests/unit/test_industrial_failure_risk.py` |

## Label and horizon policy

| Rule | Implementation |
| --- | --- |
| Horizon | Versioned `prediction_horizon_hours` (CI: 24h; eval: 48h) |
| Positive | Failure in `(prediction_time, prediction_time + H]` |
| Negative | Matured horizon without failure |
| Indeterminate | Censoring, post-failure, recovery, immature horizon |
| Training eligibility | `horizon_outcome_maturity_time <= partition cutoff` |
| Operational scoring | Rows may be scored before horizon matures; **evaluation** excludes immature outcomes via `eligible_eval_rows` (not an operational eligibility gate) |
| Forbidden features | Oracle labels, TTF/RUL, runtime/service hours (TD-M04) |

## M10A — dataset adequacy (12-machine profile investigation)

**Root cause of suppressed chronological metrics on the M09 12-machine cohort:**

| Factor | Finding |
| --- | --- |
| Failures | 3 / 12 machines; failure times `2026-01-04T02:00:00Z` and `2026-01-05T02:00:00Z` |
| Observation window | 7 days (`2026-01-01`–`2026-01-07`) |
| Horizon | 48h prospective |
| Chronological eval start | `2026-01-05T14:00:00Z` (after all failures) |
| Eval-eligible rows (known assets) | 12 rows, **0 positives**, 12 negatives |
| Asset-disjoint eval | 66 rows, **0 positives** (same temporal misalignment) |
| Suppression code | `insufficient_class_support_in_evaluation` (zero positives) |

Failures completed before the held-out time slice, so no at-risk readings remain with a failure inside the forward horizon. Short calendar span plus 50/20/30 chronological split on sparse timestamps amplified attrition.

## M10A — prespecified bounded evaluation profile (single pass)

| Parameter | Prespecified value | Notes |
| --- | --- | --- |
| Generator config | `configs/synthetic_fault_failure_risk_m10a.yaml` | No generator code changes |
| Output | `.generated/failure_risk_m10a/fault/raw/` | Does not touch tracked `data/` |
| Machines | **80** | Target band 60–120 |
| Calendar | 14 days (`2026-01-01`–`2026-01-14`) | Extends observability only via config |
| M04 seed | **2026121610** | Not searched |
| Readings / machine / day | 3 | Same as M09 reliability eval |
| Horizon `H` | **48h** | Same as local eval |
| Split policy | train 0.5 / calibration 0.2 / unseen assets 0.25 | Same as `failure_risk_local.yaml` |
| Model / partition seed | **2026121610** | Asset holdout deterministic |
| Min class support (code) | ≥1 positive and ≥1 negative eval row; ≥3 machines (limitation flag only) | `definitions.py` |
| Threshold | 0.5 fixed | No test-set tuning |
| Calibration | Sigmoid on calibration partition when ≥12 rows and both classes | No test fitting |

**Resource consumption:** 6 720 telemetry rows, 80 reliability episodes, 20 simulated failures; one local pipeline run (~seconds on laptop).

## M10A — validation design checks

| Check | Status |
| --- | --- |
| Chronological train / calibration / test boundaries | Manifest `chronological_partition` (eval from `2026-01-10T14:00:00Z`) |
| Mature training outcomes | `train_eligible_rows` = 1 572 |
| Independent asset holdout | 20 unseen machines (25%) |
| No test-set fitting / threshold search | Fixed 0.5; calibration on calibration slice only |
| Forbidden / oracle features | Allowlist tests; TD-M04 exposure excluded |
| No post-failure scoring | `post_failure_not_at_risk` exclusions |
| Partition reconciliation | `cohort_attrition.json` vs labelled row counts |

## CI smoke (2 assets, 1 failure)

| Item | Result |
| --- | --- |
| Run ID | `FRISK-d7adbccf951784c3` |
| Rows labeled | 36 |
| Held-out eval rows | **0** (suppressed metrics) |
| Outperform claim | **NO CLAIM** (`no_matured_evaluation_rows`) |
| Purpose | Contract, manifest, validate-existing-run |

## Local eval profile (12 assets, `.generated/reliability_eval/`)

| Attrition | Count |
| --- | ---: |
| Total scored rows | 504 |
| Prospective positives (all rows) | 36 |
| Eval-eligible (chronological holdout) | 12 |
| Chronological eval positives | **0** |

Held-out chronological eval: **metrics suppressed**. No predictive superiority claim on this slice.

## M10A chronological holdout (known assets, pipeline default)

**Run ID:** `FRISK-150a1e326fd569ed`
**Design:** Chronological evaluation on **known** machines after train/calibration cutoffs.

| Partition | Count |
| --- | ---: |
| Total scored rows | 6 720 |
| Prospective positives (all rows) | 240 |
| Train-eligible | 1 572 |
| Calibration-eligible | 192 |
| **Eval-eligible (chronological)** | **640** |
| Eval positives / negatives | **10 / 630** |
| Independent machines in eval | 47 |
| Asset-disjoint rows (separate design) | 1 246 |

### Model comparison (identical 640 eval rows)

Scores for logistic/RF are **calibrated** when calibration support is available; baselines are uncalibrated.

| Model | Status | PR-AUC | ROC-AUC | Precision | Recall | F1 | Brier | ECE | Alert rate | Lead median (h) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| majority_baseline | available | 0.0156 | 0.500 | — | 0.00 | — | 0.0159 | 0.0225 | 0.00 | — |
| heuristic_point_in_time | available | 0.0122 | 0.282 | 0.0034 | 0.10 | 0.0066 | 0.414 | 0.474 | 0.456 | 18.0 |
| logistic_regression (calibrated) | available | 0.0207 | 0.609 | — | 0.00 | — | 0.0464 | 0.172 | 0.00 | — |
| random_forest (calibrated) | available | 0.0149 | 0.436 | — | 0.00 | — | 0.0450 | 0.172 | 0.00 | — |

**Confusion matrices (calibrated learned models at 0.5):** all negatives predicted at threshold — TP=0, FN=10, TN=630, FP=0.

`outperform_claim`: mechanical PR-AUC ordering shows logistic > heuristic on this slice; **not** interpreted as production readiness (class imbalance, synthetic cohort, threshold not cost-tuned).

### Calibration

| Item | Assessment |
| --- | --- |
| Calibration fit | Sigmoid on 192 calibration rows (both classes present) |
| Majority / heuristic | ECE computed on reported probabilities |
| Learned at 0.5 | High ECE driven by collapsed alerts (all scores &lt; 0.5 after calibration) |
| Raw vs calibrated | Supplementary asset-disjoint analysis below includes `*_raw` rows |

### Asset-disjoint holdout (separate design, assurance replay)

**File:** `.generated/failure_risk_m10a_eval/reports/asset_disjoint_evaluation.json`
**Rows:** 1 246 (60 positives, 1 186 negatives), **20** machines — not emitted by default pipeline artefact set.

| Model | PR-AUC | ROC-AUC | Recall | Alert rate |
| --- | ---: | ---: | ---: | ---: |
| majority_baseline | 0.0482 | 0.500 | 0.00 | 0.00 |
| heuristic_point_in_time | 0.0706 | 0.596 | 0.45 | 0.302 |
| logistic_regression_raw | 0.1040 | 0.651 | 0.00 | 0.00 |
| logistic_regression_calibrated | 0.0334 | 0.551 | 0.00 | 0.00 |
| random_forest_raw | 0.0860 | 0.561 | 0.133 | 0.344 |
| random_forest_calibrated | 0.0345 | 0.536 | 0.00 | 0.00 |

## Predictive limitations (M10A)

- Extreme class imbalance in chronological eval (10 positives in 640 rows).
- Fixed 0.5 threshold suppresses learned-model alerts after calibration on chronological slice.
- Synthetic M04 trajectories ≠ plant failure physics.
- Row-level metrics over-sample correlated sensor readings per machine.
- Asset-disjoint and chronological designs answer different generalisation questions; both reported separately.

## Implementation note (sklearn 1.9)

`CalibratedClassifierCV(cv="prefit")` removed in scikit-learn 1.9; calibration uses `FrozenEstimator` with the same partition semantics. Required for M10A calibration partition with adequate support.

## Feature allowlist

Lag/rolling statistics, baseline deviation, missingness, threshold position, degradation index, rate-of-change — **excluding** corrupted operational exposure fields.

## Validation gates (M10A assurance)

| Gate | Result |
| --- | --- |
| Focused M10 tests | **13** passed |
| Full pytest | **329** passed, **0** skipped |
| Coverage | **82%** |
| `make quality` | PASS |
| `make validate-all` | PASS |
| `make industrial-eda-ci-smoke` (`ingest-ci`) | PASS |
| `validate-existing-run` (M10A eval) | PASS |
| `uv lock --check` | PASS |
| `git diff --check` | PASS |
| Historical PRE=POST | `data_quality_report.md` `f1b42ca4…`; `production_events.jsonl` `d0801444…` |

## Manifest verification

M10A manifest: `.generated/failure_risk_m10a_eval/failure_risk_manifest.json` — input hashes, partition metadata, artefact SHA-256 checksums verified via `validate-existing-run`.

## Coordinator disposition

**LOCAL GO (M10 + M10A predictive assurance)** — pending coordinator review. No commit/push.
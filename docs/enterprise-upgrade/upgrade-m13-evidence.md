# UPGRADE-M13 evidence — industrial MLOps foundation

**Authorised baseline:** `ef80b1555d3a1c9c1d37a963ca867fec66cc86c4` (hosted CI **50448170267** SUCCESS).
**Mode:** local — **no commit/push.**
**Gate C′:** **incomplete** (UPGRADE-M16/M17 still required).

## Deliverables

| Artefact | Location |
| --- | --- |
| Package | `manufacturing_intelligence.industrial_mlops` |
| CI config | `configs/industrial_mlops_ci.yaml` |
| Local / M10A config | `configs/industrial_mlops_local.yaml` |
| Runbook | `docs/engineering/industrial-mlops.md` |
| Trade-off | `docs/trade-offs/td-m13-local-registry-vs-managed-mlops.md` |
| Fixtures | `tests/fixtures/industrial_mlops/` |
| Tests | `tests/unit/test_industrial_mlops.py` |

## Capabilities (bounded local)

| Area | Implementation | Label |
| --- | --- | --- |
| Experiment tracking | Dataset checksums, schema version, seeds, env identity, metrics JSON | implemented |
| Model registry | Versioned JSON registry, candidate/approved/rejected/archived | implemented |
| Promotion | Prespecified criteria; demonstration vs production separation | implemented |
| Inference API | FastAPI health/ready/predict; JSON linear models only | implemented |
| Monitoring | PSI drift, missingness, schema violations, mature-label recall | implemented |
| Retraining demo | Drift trigger → challenger → compare → audit | implemented |
| M10 reuse | Reads existing M10A manifests; **no** pipeline rebuild | implemented |

## M10A candidate promotion disposition

Local run `make industrial-mlops-m10a-local` (or `industrial-mlops-local` with existing M10A outputs):

| Field | Value |
| --- | --- |
| M10A run ID | `FRISK-150a1e326fd569ed` |
| Model evaluated | `logistic_regression` (calibrated scores in M10 holdout) |
| PR-AUC | 0.0207 |
| Recall @ 0.5 | 0.00 |
| Alert rate | 0.00 |
| Eval positives | 10 (640 mature rows) |
| **Promotion approved** | **false** |
| **Reason code** | `prespecified_pr_auc_not_met` (also fails recall/alert criteria) |

Criteria were **not** weakened to manufacture a GO.

## Targeted acceptance assurance (M13)

### Retraining — actual fit (not simulated)

| Finding | Evidence |
| --- | --- |
| Drift trigger fits a **new** JSON linear model | `retraining.py` `train_fixture_linear_model` + `export_linear_model` on train fold only |
| Train/eval separation | Chronological tail holdout (`partition_versioned_training_rows`, default 25%) |
| Provenance | `retraining_audit.json`: `training_input_sha256`, row counts, `challenger_artefact_sha256` |
| Challenger promotion metrics | Holdout-only `_fixture_evaluation_metrics` (no fabricated PR-AUC/recall) |
| Registry gate | Challenger promoted only if holdout metrics **and** retrain compare both pass (CI: **false** / **rejected**) |
| Limitation | Initial v1 champion trained on full fixture before holdout policy; retrain challenger trains on train fold only |

Regression: `test_retraining_fits_new_artefact_with_holdout_separation`, `test_partition_training_rows_is_chronological`.

### Rollback — superseded champion restored

Prior pipeline only rolled back when challenger never became champion (no-op). **Fixed:**

| Step | Registry champion |
| --- | --- |
| Approve `fixture-champion-v1` | v1 |
| Approve `fixture-champion-v2` (successor) | v2 (v1 → `archived`) |
| `rollback_v2_to_v1` | v1 (`v2` → `archived`) |

Audit: `governance/champion_transition_audit.json`. Inference after rollback serves **v1** artefact SHA (`test_champion_v1_v2_rollback_and_inference`).

M10A candidate remains **rejected**; promotion criteria unchanged.

## Fixture champion path

Synthetic fixture v1 meets prespecified thresholds → **approved_demonstration** → successor v2 promotion demo → rollback to v1.

## Inference API

| Check | Result |
| --- | --- |
| Fail-closed without champion | 503 |
| Ready with approved fixture champion | ready=true |
| Prediction contract + correlation ID | 200 + advisory metadata |
| Schema mismatch | 422 |
| Pickle loading | not implemented |

## Drift and retraining

| Item | CI fixture profile |
| --- | --- |
| PSI bins / threshold | 10 / 0.25 |
| Min samples | 30 |
| Drift alerts | feature + prediction (shifted current batch) |
| Retraining triggered | yes (drift alert) |
| Challenger retrain | New artefact on train fold; compare on holdout |
| Challenger promotion | Holdout metrics + prespecified criteria (typically rejected) |
| Successor rollback | v2 approved then rolled back to v1 with audit trail |

## Run IDs

| Profile | Run ID |
| --- | --- |
| CI | `MLOPS-b5b881565e46128b` |
| Local + M10A | `MLOPS-ba35571605d18f07` |

## Validation gates

| Gate | Result |
| --- | --- |
| Focused M13 tests | **10** passed, **0** skipped |
| Full pytest (`make quality`) | **369** passed, **0** skipped |
| Coverage | **81%** (6 warnings: FastAPI/httpx deprecations, sklearn in other tests) |
| `make industrial-mlops-ci` | PASS |
| `make validate-industrial-mlops-ci` | PASS |
| `make quality` | PASS (after evidence doc) |
| `make validate-all` | PASS |
| `uv lock --check` | PASS |
| `git diff --check` | PASS |
| Historical PRE=POST | `data_quality_report.md` `f1b42ca4…`; `production_events.jsonl` `d0801444…` |

## Deferred Gate C′ dependencies

| Milestone | Need |
| --- | --- |
| UPGRADE-M16 | Quality ML workload + held-out metrics for cross-model acceptance |
| UPGRADE-M17 | CV pilot metrics |
| UPGRADE-M19 | Explainability depth for promoted models |

## Coordinator disposition

**LOCAL GO (UPGRADE-M13 bounded MLOps foundation)** — Gate C′ remains **incomplete**. No commit/push.
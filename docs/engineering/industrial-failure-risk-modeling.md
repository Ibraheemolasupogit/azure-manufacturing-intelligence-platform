# Industrial failure-risk modeling (UPGRADE-M10)

## Question

Can supervised models identify equipment failures within a versioned future horizon better than transparent baselines and the maintenance heuristic — on synthetic M04 cohorts with leakage-safe features?

Answers are **evidence-bound**; CI smoke does not assert predictive superiority.

## Prediction target

For each operational sensor reading at `prediction_time`:

- **Positive:** failure time in `(prediction_time, prediction_time + H]` (hours).
- **Negative:** no failure in that interval and the full horizon is observed before window end.
- **Indeterminate:** post-failure, recovery, or insufficient follow-up (not scored as negative).

Horizon maturity gates training and evaluation cutoffs (`horizon_outcome_maturity_time`).

Machine-level failure times come from `reliability_observations.jsonl` (not row-level `right_censored` flags in `ground_truth_labels`, which reflect point-in-time M04 semantics before failure occurs).

## Features

Reuse `manufacturing_intelligence.features.industrial` with an explicit allowlist that **excludes** `runtime_hours` and `service_hours_since_maintenance` (TD-M04-EXPOSURE). Oracle labels, TTF/RUL, and fault taxonomy fields are forbidden.

## Splits

- Chronological train / calibration / evaluation on known assets.
- Optional asset holdout fraction for disjoint generalisation reporting.
- Independent evaluation units are **machines**, not sensor rows.

## Models and baselines

| ID | Method |
| --- | --- |
| A | Training prevalence (majority) |
| B | Point-in-time heuristic (threshold deviation blend) |
| C | Logistic regression (scaled) |
| D | Random forest (when row/support thresholds pass) |

Calibration (sigmoid) fits on the calibration partition only when support allows.

## Execution

```bash
make generate-fault-ci
make failure-risk-ci
make validate-failure-risk-ci

# 12-machine methodological cohort (may suppress chronological metrics — see M10A evidence)
make failure-risk-eval-local

# M10A bounded predictive assurance (80 machines, .generated/ only)
make failure-risk-m10a-eval
```

Package: `manufacturing_intelligence.industrial_failure_risk`
Configs: `configs/failure_risk_ci.yaml`, `configs/failure_risk_local.yaml`, `configs/failure_risk_m10a_eval.yaml`

Immature horizon labels may still be scored for lineage; **evaluation** rows require matured outcomes (`eligible_eval_rows`). Asset-disjoint metrics use a separate holdout design from chronological eval (M10A assurance writes `asset_disjoint_evaluation.json`).
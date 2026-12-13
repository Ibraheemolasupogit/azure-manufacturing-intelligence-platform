# Industrial reliability modeling (UPGRADE-M09)

## Purpose

Deterministic pilot for **right-censored survival analysis**, exposure-based incidence, and **bounded conditional RUL** on M04 synthetic fault outputs. Not calibrated plant reliability.

## Statistical unit

One **reliability episode** per `machine_id` per simulation window, sourced from `reliability_observations.jsonl` with joins to `failure_events.jsonl` and `maintenance_events.jsonl`.

| Field | Definition |
| --- | --- |
| Time-to-event | Hours from `observation_start` to failure `event_time` or administrative `observation_end` |
| Event indicator | `failed_during_window` (failure) vs `right_censored` |
| Operational exposure | `operational_exposure_hours` from M04 (distinct from calendar elapsed time; see TD-M04-EXPOSURE) |
| Calendar incidence | Failures ÷ Σ calendar hours at risk (reported when operational incidence is suppressed) |

Preventive maintenance is **not** modeled as failure.

## Methods

- **Kaplan–Meier** with Greenwood standard errors, normal-approximation CIs, RMST to a configured horizon, median when survival crosses 0.5.
- **Weibull MLE** with right-censored likelihood; suppressed when independent assets or failure counts are below governance thresholds (CI smoke: 2 assets). Available fits on small eval cohorts are **exploratory**; parameter intervals are not implemented.
- **RUL pilot**: conditional survival \(S(t+u)/S(t)\) from fitted Weibull when eligible; retrospective full-cohort fit (not held-out prediction). Oracle `ground_truth_labels` are checksum-audited only and never used as features or forecasts.
- **Incidence**: operational-hour incidence is suppressed when M04 exposure fails `audit_operational_exposure`; calendar-hour at-risk incidence is reported separately without substituting denominators.

## Execution

```bash
make generate-fault-ci
make industrial-reliability-ci
make validate-industrial-reliability-ci

# Local methodological cohort (12 machines, under .generated/)
make industrial-reliability-eval-local
```

Package: `manufacturing_intelligence.industrial_reliability`
Configs: `configs/industrial_reliability_ci.yaml`, `configs/industrial_reliability_local.yaml`
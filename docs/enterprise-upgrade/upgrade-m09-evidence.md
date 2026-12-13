# UPGRADE-M09 / M09A evidence — industrial reliability, survival and RUL pilot

**Authorised baseline:** `be6e134e07e8dde0a7c4ca93fb66b43cc337ce48` (hosted CI **49040122199** SUCCESS — M08 accepted).
**Prerequisite:** M00–M08B. **Mode:** local — **no commit/push.**
**M09A assurance pass:** exposure audit, survival reconciliation, Weibull/RUL limitations, corrective MTTR (M04 generator **not** modified).

## Deliverables

| Artefact | Location |
| --- | --- |
| Package | `manufacturing_intelligence.industrial_reliability` |
| CI config | `configs/industrial_reliability_ci.yaml` |
| Eval config | `configs/industrial_reliability_local.yaml` + `configs/synthetic_fault_reliability_eval.yaml` |
| Engineering doc | `docs/engineering/industrial-reliability-modeling.md` |
| Trade-offs | `td-m09-reliability-censoring.md`, `td-m04-operational-exposure-double-count.md` |
| Tests | `tests/unit/test_industrial_reliability_survival.py` |

## Cohort contract (M04 outputs)

- **Unit:** one episode per `machine_id` from `reliability_observations.jsonl`
- **Time:** calendar hours from `observation_start` to failure or administrative censor (Kaplan–Meier / Weibull)
- **Exposure:** `operational_exposure_hours` audited; not rescaled by M09
- **Guards:** failure XOR censor; no duplicate machines; failure inside window; censored rows omit `event_time`

---

## M09A — exposure defect (TD-M04-EXPOSURE)

**Root cause:** `machine_runtime[machine_id] += 8.0` inside the per-sensor loop in committed `fault_simulation/engine.py`, plus post-failure accumulation.

**CI profile (`synthetic_fault_ci.yaml`):** 2 machines × 3 days × 3 readings/day × 2 sensor types.

| Quantity | Hours |
| --- | --- |
| Reported combined operational exposure | **288** |
| Combined observation windows (calendar) | **142** |
| Combined calendar time at risk (survival) | **73** (2 h failure + 71 h censor) |

**Affected consumers:** `reliability_observations.jsonl`, M04 summaries, M09 incidence denominators (operational). Survival time axis **unaffected**.

**M09A mitigation:** `audit_operational_exposure` + suppression of `observed_failure_incidence_per_operational_hour` when unjustified. Separate **calendar** metric: `observed_first_failure_incidence_per_calendar_hour_at_risk` (no silent substitution).

**Remediation:** bounded proposal in `docs/trade-offs/td-m04-operational-exposure-double-count.md` (coordinator approval required before M04 patch).

---

## M09A — survival assurance (eval cohort, calendar times)

Failures at **74 h** (1 machine) and **98 h** (2 machines, tied). Administrative censor at **167 h** (9 machines).

### Kaplan–Meier risk set

| Time (h) | At risk | Events | Censored | S(t) after step | Greenwood SE |
| --- | ---: | ---: | ---: | ---: | ---: |
| 74 | 12 | 1 | 0 | 11/12 ≈ 0.917 | ≈0.080 |
| 98 | 11 | 2 | 0 | 9/12 = 0.75 | ≈0.125 |
| 167 | 9 | 0 | 9 | 0.75 (unchanged) | — |

- **Sample:** 12 episodes, 3 events, 9 censored (reconciled).
- **Ties at 98 h:** handled in single risk-set step (2 deaths, 11 at risk).
- **Median survival:** not estimable (S(t) > 0.5 at last event).
- **RMST @ 72 h:** 72.0 (no failures before horizon; restriction valid).
- **S(24/48/72 h):** 1.0 (latest event 98 h).

Reference unit tests: `test_kaplan_meier_*`, `test_eval_survival_risk_set_at_74_and_98_hours`.

---

## M09A — Weibull and RUL (exploratory)

Eval cohort: 12 assets, 3 failures → MLE **available** but **exploratory**.

| Topic | Disposition |
| --- | --- |
| Shape / scale (MLE) | ≈1.77 / ≈330.4 |
| Parameter uncertainty | **Unavailable** (`fisher_information_not_implemented`) |
| Fitting mode | Retrospective full-cohort MLE — **not** held-out prediction |
| Identifiability | `exploratory_small_sample` limitation emitted |
| Scale vs support | Scale ≫ max observed time (~167 h) → tail extrapolation unsupported |
| RUL @ landmark 2 h | Conditional survival emitted; limitations include retrospective fit |
| Oracle labels | Not used (`predictive_performance_evaluated`: false) |

---

## M09A — maintenance metrics

| Metric | CI smoke | Eval cohort |
| --- | --- | --- |
| Operational incidence | **null** (suppressed: exposure not justified) | **null** (suppressed) |
| Calendar incidence (per h at risk) | ≈0.0137 (1/73) | ≈0.00169 (3/1773) |
| MTBF | null (non-recurrent) | null |
| MTTR (corrective only) | null (1 corrective event) | **≈2.97 h** (3 corrective; excludes 1 preventive @ 4 h) |
| MTTR provenance | — | `downtime_minutes` on `event_type=corrective` rows (synthetic restoration interval) |

Prior M09 evidence MTTR ≈3.22 h incorrectly pooled preventive maintenance (240 min).

---

## CI smoke results (2 assets, post–M09A)

| Metric | Value |
| --- | --- |
| Episodes | 2 |
| Failures | 1 |
| Right-censored | 1 |
| Run ID | `REL-fa046fdb073d6187` |
| KM median (hours) | 2.0 |
| KM RMST @ 48h | 25.0 |
| Weibull | **suppressed** (`insufficient_independent_assets`) |
| Operational incidence | **null** (exposure audit failed) |
| Calendar incidence | ≈0.0137 |
| MTTR | null |
| RUL pilot | **unavailable** (Weibull suppressed) |

---

## Validation gates (M09 + M09A)

| Gate | Result |
| --- | --- |
| Focused M09/M09A tests | **17** passed |
| Full pytest | **316** passed, **0** skipped |
| Coverage | **82%** |
| `make quality` | PASS |
| `make validate-all` | PASS |
| `make industrial-eda-ci-smoke` (incl. M09, `ingest-ci`) | PASS |
| `make verify-environment` | PASS |
| `uv lock --check` / `git diff --check` | PASS |
| Historical PRE=POST | `data_quality_report.md` `f1b42ca4…`; `production_events.jsonl` `d0801444…` |

---

## Coordinator disposition

**LOCAL GO (M09 + M09A assurance)** — pending coordinator review. No commit/push. Stop for approval before merge and before any M04 generator fix.
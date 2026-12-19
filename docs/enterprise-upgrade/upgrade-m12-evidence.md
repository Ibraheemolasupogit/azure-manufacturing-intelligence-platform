# UPGRADE-M12 — Industrial experimentation and causal inference

**Baseline:** `22252bd06ee6bab5ac58fc90fb0157e86e27b590`
**Capability status:** **implemented (local)** — synthetic RCT + labelled observational demo
**No commit/push** in this pass.

## Industrial question

Does a revised preventive-maintenance policy reduce unplanned downtime without disproportionate maintenance expenditure?

## Design

| Element | Specification |
| --- | --- |
| Experimental unit | `machine_id`; optional cluster randomization via `machines_per_cluster` |
| Arms | `baseline_pm_policy` vs `revised_pm_policy` |
| Assignment | Seeded manifest `.generated/.../experiment/assignment_manifest.json` |
| Counterfactual source | **M12 policy simulator** (`m12_maintenance_policy_counterfactual_v1`) — **not** M04 generator |
| M04 validity | Read-only check: **does not** support randomized maintenance intervention (observational trajectories) |
| Primary outcome | Unplanned downtime hours per machine over operating horizon |
| Secondary outcome | Total maintenance cost (currency units, positive = spend) |
| Estimand (RCT) | ITT mean difference (intervention − control) |
| Horizon / censoring | Fixed operating-hours horizon; administrative censoring at horizon |
| Guardrails | Minimum availability ratio across machines |
| Success criteria | Primary downtime reduction, cost ratio ≤ threshold, guardrails met |

## Primary numerical results (synthetic simulator)

### CI profile (`2026.12-upgrade-m12-ci`)

- **Run id:** `EXP-28e2e24f4e694d2e`
- **Machines:** 24 (15 intervention / 9 control)
- **Primary mean difference:** **−23.78 h** (95% CI [−31.65, −15.90]); permutation *p* = 0.0005
- **Cost mean difference:** −8807 currency (intervention lower)
- **Cost ratio (intervention/control):** 0.64
- **Predefined verdict:** `success_per_prespecified_criteria`
- **Cohen's d:** −2.60

### Local methodological profile (`2026.12-upgrade-m12-local`)

- **Run id:** `EXP-fedc82bf3505560c`
- **Machines:** 64 (cluster-randomized, `machines_per_cluster=4`)
- **Primary mean difference:** **−42.80 h** (95% CI [−53.89, −31.71]); permutation *p* = 0.0002
- **Cost ratio:** 0.61
- **Predefined verdict:** `success_per_prespecified_criteria`

## What this proves vs assumes

| Proves (locally) | Assumed / not proved |
| --- | --- |
| Reproducible RCT workflow, manifest lineage, integrity tests | Parameters calibrated to any real plant |
| Under simulator physics, revised PM lowers downtime with cost trade-off documented | M04 historical labels imply causal maintenance effects |
| Observational DAG + adjustment demo with overlap/sensitivity | No unmeasured confounding in real factories |
| | Automatic maintenance actions, cloud spend, production ROI |

## Observational causal case study

- Separate synthetic cohort with **wear_index → treatment → downtime** confounding.
- OLS adjustment on `wear_index`, positivity strata, Rosenbaum Γ sensitivity.
- Labelled **observational_synthetic_demo_only** — residual confounding explicit.
- Does **not** substitute for M04 counterfactual identification.

## Commands

```bash
make industrial-experimentation-ci
make validate-industrial-experimentation-ci
make industrial-experimentation-eval-local
.venv/bin/python -m pytest tests/unit/test_m12_industrial_experimentation.py -v
```

## Tests

- Focused M12: **7 passed, 0 skipped** (2026-12-19 local run).

## Artefacts

| Artefact | Path |
| --- | --- |
| Engineering runbook | `docs/engineering/industrial-experimentation.md` |
| Identification ADR | `docs/trade-offs/td-m12-causal-identification.md` |
| Module | `src/manufacturing_intelligence/industrial_experimentation/` |
| CI outputs | `.generated/ci/industrial_experimentation/` |
| Local outputs | `.generated/industrial_experimentation/` |

## Blockers

None for local GO. Hosted CI re-run pending coordinator push.

## LOCAL GO / NO-GO

**GO** — prespecified synthetic RCT, honest M04 limitation, observational demo with identification caveats, validators green pending full gate commands below.
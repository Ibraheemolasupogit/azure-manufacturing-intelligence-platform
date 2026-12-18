# Enterprise Upgrade — Current State

_Last updated: 2026-12-16 — UPGRADE-M10 / M10A failure-risk models and predictive assurance (LOCAL GO; awaiting coordinator review)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **96d31bf** (hosted CI **49073144653** SUCCESS — M09/M09A accepted) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M09 / M09A** (`96d31bf`) |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M10** — Validated industrial failure-risk models (Brief M14).
**UPGRADE-M10A** — Final predictive evaluation assurance (complete locally).

**Status:** M10 + M10A complete locally — **awaiting coordinator review**. **No commit/push.**

**Prerequisite:** M00–M09A at `96d31bf`.

## Completed upgrade artefacts (M00–M10A local work)

- M00–M09A — see respective evidence files
- **UPGRADE-M10 / M10A:** `manufacturing_intelligence.industrial_failure_risk` — `upgrade-m10-evidence.md`, `td-m10-failure-prediction-validity.md`

## M10 capability snapshot

| Area | Local status |
| --- | --- |
| Prospective labels | Horizon `H` with indeterminate censoring |
| Features | M05 causal allowlist; excludes TD-M04 runtime fields |
| Models | Majority, heuristic, logistic, optional RF |
| Evaluation | PR-AUC, calibration, lead time, suppression rules |
| M10A eval cohort | 80 machines, 14-day synthetic window — chronological metrics **available** |
| CI smoke | `industrial-eda-ci-smoke` includes `failure-risk-ci` |

## Known constraints

- CI profile (2 assets) validates pipeline only; held-out metrics suppressed
- 12-machine `.generated/reliability_eval/` profile: chronological eval has **zero** positive support (documented in M10A evidence)
- No M04 generator changes; no historical `data/` regeneration
- Default pipeline reports **chronological** holdout; asset-disjoint metrics require separate assurance artefact

## Next milestone

**UPGRADE-M11** — integrated vertical slice (not authorised).

## Outstanding work

- Coordinator sign-off on **UPGRADE-M10 / M10A**
- **RB-1:** Azure / Foundry before UPGRADE-M26
# Enterprise Upgrade — Current State

_Last updated: 2026-12-13 — UPGRADE-M09 + M09A assurance (LOCAL GO; awaiting coordinator review)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **be6e134** (hosted CI **49040122199** SUCCESS — M08) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M08** (`be6e134`) |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M09 / M09A** — Industrial reliability pilot + statistical assurance (Brief M11/M15 scope).

**Status:** M09 implementation and M09A assurance complete locally — **awaiting coordinator review**. **No commit/push.**

**Prerequisite:** M00–M08B at baseline `be6e134`.

## Completed upgrade artefacts (M00–M09A local work)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03** through **UPGRADE-M08B** — see respective evidence files
- **UPGRADE-M09 / M09A:** `manufacturing_intelligence.industrial_reliability` — `upgrade-m09-evidence.md`, `td-m09-reliability-censoring.md`, `td-m04-operational-exposure-double-count.md`

## M09 capability snapshot

| Area | Local status |
| --- | --- |
| Cohort contract | M04 reliability episodes with censoring guards |
| Kaplan–Meier | Risk table, Greenwood CIs, RMST, horizons |
| Weibull pilot | MLE with suppression + exploratory limitations |
| RUL pilot | Conditional Weibull; retrospective-fit disclaimers |
| Exposure / incidence | Operational incidence suppressed when M04 exposure unjustified; calendar incidence reported separately |
| CI smoke | `make industrial-eda-ci-smoke` includes reliability validate |

## Known constraints

- Synthetic data only; tracked `data/` unchanged
- M04 `operational_exposure_hours` double-counting documented (TD-M04-EXPOSURE); generator **not** patched in M09A
- `quality-analytics-ci` reads **tracked** `data/interim/accepted/` (not `ingest-ci` output)
- Use `make ingest-ci` for CI interim sandbox only
- Parametric reliability claims require eval cohort (12 machines), exploratory only with 3 failures

## Next milestone

**UPGRADE-M10** — not authorised (failure-risk classifier).

## Outstanding work

- Coordinator sign-off on **UPGRADE-M09 / M09A**
- Optional **M04 exposure remediation** per TD-M04-EXPOSURE (coordinator approval)
- **RB-1:** Azure / Foundry before UPGRADE-M26
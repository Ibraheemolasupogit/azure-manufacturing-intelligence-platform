# Enterprise Upgrade — Current State

_Last updated: 2026-12-12 — UPGRADE-M08B statistical consistency (LOCAL GO; awaiting coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **41b3179** (hosted CI **48940023640** SUCCESS) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M03** (`7a0dfc1`) |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M08** — Industrial EDA and statistical framework (Brief M08).

**Status:** M08 + **M08A** + **M08B** complete locally — **awaiting coordinator approval**. **No commit/push.**

**Prerequisite:** M00–M07A local work at baseline `41b3179`.

## Completed upgrade artefacts (M00–M08 local work)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03** through **UPGRADE-M07A** — see respective evidence files
- **UPGRADE-M08 / M08A / M08B:** `manufacturing_intelligence.industrial_eda` — `upgrade-m08-evidence.md`, `td-m08-statistical-assumptions.md`

## M08 capability snapshot

| Area | Local status |
| --- | --- |
| Statistical units + suppression | `sampling_units.py`, guarded correlations |
| Studies A–D | Aligned Study B/D measurement comparability |
| SPC reuse | Quality CI before EDA; fresh `.generated/ci` reset in hosted CI |
| CI smoke | `make industrial-eda-ci-smoke` (isolated CI artefacts) |

## Known constraints

- Synthetic data only; tracked `data/` unchanged
- `quality-analytics-ci` reads **tracked** `data/interim/accepted/` (not `ingest-ci` output)
- Use `make ingest-ci` for CI interim sandbox only

## Next milestone

**UPGRADE-M09** — not authorised.

## Outstanding work

- Coordinator sign-off on **UPGRADE-M07** and **UPGRADE-M08** (post-M08B)
- **RB-1:** Azure / Foundry before UPGRADE-M26
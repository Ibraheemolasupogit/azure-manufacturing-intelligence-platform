# Enterprise Upgrade — Current State

_Last updated: 2026-12-12 — UPGRADE-M07/M07A pre-commit assurance (LOCAL GO; awaiting coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **64d433f** (hosted CI **47485543999** SUCCESS) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M03** (`7a0dfc1`) |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M07** — Governed manufacturing KPI and OEE engine (Brief M07).

**Status:** M07 complete locally — **awaiting coordinator approval**. **No commit/push.**

**Prerequisite:** M00–M06D accepted at baseline `64d433f`.

**Mode:** Code + tests + docs + CI targets for M07 KPI engine.

## Completed upgrade artefacts (M00–M07 local work)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03:** industrial domain contracts
- **UPGRADE-M04 / M04A–C:** fault simulation, CR-2 — `upgrade-m04-evidence.md`
- **UPGRADE-M05 / M05A / M05B:** features, anomaly, assurance — `upgrade-m05-evidence.md`
- **UPGRADE-M06 / M06D:** industrial streaming + coverage isolation — `upgrade-m06-evidence.md`
- **UPGRADE-M07:** `manufacturing_intelligence.manufacturing_kpi`, OEE engine — `upgrade-m07-evidence.md`

## M07 capability snapshot

| Area | Local status |
| --- | --- |
| OEE components (availability / performance / quality) | Implemented with fail-closed nulls |
| Time evidence contract + synthetic supplemental schedules | Implemented under `.generated/` |
| Machine / line / plant ratio-of-sums aggregation | Implemented |
| Dashboard-ready CSV (isolated output) | Implemented |
| Historical dashboard CSV rewrite | Not in scope |

## Known constraints

- Synthetic data only; CR-2 — tracked `data/raw/` unchanged
- Use `make ingest-ci` in automation; not `make ingest` on historical paths
- Python 3.11.x enforced
- M08 EDA not started

## Next milestone

**UPGRADE-M08** — Industrial EDA — not authorised.

## Outstanding work

- Coordinator sign-off on **UPGRADE-M07**
- **RB-1:** Azure / Foundry before UPGRADE-M26
# Enterprise Upgrade — Current State

_Last updated: 2026-12-19 — UPGRADE-M11/M11A final acceptance closure (LOCAL GO; STOP for coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **5e63090** (hosted CI **50411751093** SUCCESS — M00–M10A accepted per coordinator brief) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M10 / M10A** at `5e63090` |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M11 / M11A** — Release 1 vertical slice + final integration assurance closure.

**Status:** M11 + M11A closure complete locally — **STOP for coordinator approval**. **No commit/push.**

## Completed upgrade artefacts (M00–M11A local work)

- M00–M10A — see respective evidence files
- **UPGRADE-M11:** `manufacturing_intelligence.industrial_vertical_slice` — `upgrade-m11-evidence.md`, `vertical-slice-evidence.md`, `td-m11-grounding-and-human-review.md`
- **UPGRADE-M11A:** `upgrade-m11a-evidence.md` — dual demonstration (CI partial + Release 1 local complete); pytest uses lightweight complete-evidence fixture

## Acceptance closure highlights (this pass)

| Topic | Outcome |
| --- | --- |
| Skipped M11A integration test | Removed M10A artefact dependency; fixture-backed complete-evidence contract |
| Review ledger on `--overwrite` | Rejected when ledger has decisions; regression tests added |
| Evidence wording | Profile-aware synthetic provenance in diagnosis; per-record failure-risk citations |
| Focused tests | 23 passed, **0 skipped** (M11 + M11A) |

## Capability snapshot

| Area | CI (lightweight) | Release 1 local |
| --- | --- | --- |
| Evidence catalogue | Partial / missing FR KPI | Populated KPI, anomaly, FR |
| Diagnosis | Abstain / escalate on gaps | `escalate_for_inspection` with citations |
| HITL | CLI + pytest simulated reviewer | Assurance append + ledger validation |
| Make target | `make industrial-vertical-slice-ci` | `make industrial-vertical-slice-release1-local` |

## Known constraints

- M10 CI profile: zero matured eval prediction rows (documented; not fabricated)
- Simulated grounding and local gate only until M15/M21/M23
- No M04 generator changes; no historical `data/` regeneration
- Release 1 **make** target depends on M10A eval artefacts under `.generated/` (pytest does not)

## Next milestone

**UPGRADE-M12** — experimentation / causal (per roadmap; **not authorised**).

## Outstanding work

- Coordinator sign-off on **UPGRADE-M11** and **UPGRADE-M11A**

## Safe reset checkpoint

- CI partial demo: `make industrial-vertical-slice-ci`
- Complete local demo: `make industrial-vertical-slice-release1-local`
- Evidence: `upgrade-m11-evidence.md`, `upgrade-m11a-evidence.md`, `vertical-slice-evidence.md`
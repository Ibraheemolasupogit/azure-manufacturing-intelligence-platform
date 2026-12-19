# Enterprise Upgrade — Current State

_Last updated: 2026-12-19 — UPGRADE-M12 industrial experimentation (LOCAL GO; STOP for coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **22252bd** (hosted CI **50427921715** SUCCESS — M11/M11A closure) |
| Last closed vertical slice | **UPGRADE-M11 / M11A** at `22252bd` |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M12** — Industrial experimentation and causal inference (Brief M10, §78).

**Status:** Implemented locally — **STOP for coordinator approval**. **No commit/push.**

## Completed upgrade artefacts (M00–M12 local work)

- M00–M11A — see respective evidence files
- **UPGRADE-M12:** `manufacturing_intelligence.industrial_experimentation` — `upgrade-m12-evidence.md`, `industrial-experimentation.md`, `td-m12-causal-identification.md`

## M12 snapshot

| Topic | Outcome |
| --- | --- |
| Experimental unit | Machine (optional cluster randomization) |
| Counterfactual data | Versioned policy simulator under `.generated/`; M04 read-only validity = observational only |
| CI run id | `EXP-28e2e24f4e694d2e` |
| Local run id | `EXP-fedc82bf3505560c` |
| Focused tests | 7 passed, **0 skipped** |

## Capability snapshot

| Area | Notes |
| --- | --- |
| Experimentation / causal | Synthetic RCT + observational demo; `production_causal_claim: false` in manifest |
| Release 1 vertical slice | Unchanged — `make industrial-vertical-slice-ci` / release1 local |

## Known constraints

- Simulator outcomes demonstrate methodology, not shop-floor causal effects
- TD-M04-EXPOSURE: no trusted `operational_exposure_hours` denominator in M12
- No M04 generator changes; no historical `data/` regeneration

## Next milestone

Per roadmap after coordinator sign-off on **UPGRADE-M12** (likely Phase C′ ML depth or coordinator-selected UPGRADE-M16+).

## Outstanding work

- Coordinator sign-off on **UPGRADE-M12**
- Hosted CI verification after commit/push

## Safe reset checkpoint

- CI: `make industrial-experimentation-ci` && `make validate-industrial-experimentation-ci`
- Local profile: `make industrial-experimentation-eval-local`
- Evidence: `upgrade-m12-evidence.md`
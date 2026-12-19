# Enterprise Upgrade — Current State

_Last updated: 2026-12-19 — UPGRADE-M13 industrial MLOps foundation (LOCAL GO; STOP for coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **ef80b15** (hosted CI **50448170267** SUCCESS — M12 closure) |
| Last closed vertical slice | **UPGRADE-M11 / M11A** at `22252bd` |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M13** — Industrial MLOps foundation (Brief M36–M38).

**Status:** Implemented locally — **STOP for coordinator approval**. **No commit/push.**

**Gate C′:** **Incomplete** — pending UPGRADE-M16/M17.

## Completed upgrade artefacts (M00–M13 local work)

- M00–M12 — see respective evidence files
- **UPGRADE-M13:** `manufacturing_intelligence.industrial_mlops` — `upgrade-m13-evidence.md`, `industrial-mlops.md`, `td-m13-local-registry-vs-managed-mlops.md`

## M13 snapshot

| Topic | Outcome |
| --- | --- |
| Registry | Local JSON `model_registry.json`; demonstration approval only |
| M10A promotion | **Rejected** (`prespecified_pr_auc_not_met`; zero alerts at 0.5) |
| Inference | FastAPI local contract; JSON linear artefacts |
| CI run id | `MLOPS-b5b881565e46128b` |
| Local run id | `MLOPS-ba35571605d18f07` |
| Focused tests | 8 passed, **0 skipped** |

## Capability snapshot

| Area | Notes |
| --- | --- |
| MLOps lifecycle | Fixture CI + M10A evidence bridge; monitoring PSI + bounded retrain |
| Release 1 vertical slice | Unchanged — `make industrial-vertical-slice-ci` / release1 local |
| Gate C′ | **Not complete** — M16 quality ML + M17 CV still required |

## Known constraints

- No Azure ML / MLflow deployment; no pickle deserialisation
- M10 sklearn bundles not exported — registry references evaluation evidence + stub metadata for candidates
- No `data/raw` regeneration

## Next milestone

Coordinator sign-off on **UPGRADE-M13**, then **UPGRADE-M16** / **UPGRADE-M17** (Gate C′ depth) per roadmap.

## Outstanding work

- Coordinator sign-off on **UPGRADE-M13**
- Hosted CI verification after commit/push

## Safe reset checkpoint

- CI: `make industrial-mlops-ci` && `make validate-industrial-mlops-ci`
- Local M10A path: `make industrial-mlops-m10a-local`
- Evidence: `upgrade-m13-evidence.md`
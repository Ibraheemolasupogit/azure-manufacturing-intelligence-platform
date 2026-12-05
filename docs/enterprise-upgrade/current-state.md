# Enterprise Upgrade — Current State

_Last updated: UPGRADE-M04C validate-all GenAI catalogue blocker resolution._

## Baseline

| Field | Value |
| --- | --- |
| Last accepted implementation milestone | **UPGRADE-M03** (`7a0dfc1`) |
| Hosted CI evidence (baseline) | GitHub Actions run **47447004648** — SUCCESS |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M04** — Synthetic fault injection and failure entities (Brief M03).

**M04A** — Statistical and engineering acceptance: **complete locally**.

**M04B** — Temporal label semantics correction: **complete locally**.

**M04C** — `validate-all` GenAI catalogue blocker: **complete locally** (portfolio drift / `make ingest` ordering — see evidence).

**Status:** Awaiting coordinator approval before commit. **Do not start M05** until authorised.

**Mode:** Code + tests + docs — **no commit/push**.

## Completed upgrade artefacts (M00–M04 local)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03:** industrial domain contracts
- **UPGRADE-M04 / M04A:** fault simulation, CR-2, CI fault smoke in workflow, disposition/label fixes, `upgrade-m04-evidence.md` (includes M04A)

## Outstanding work

- Coordinator sign-off on **UPGRADE-M04** (incl. M04A assurance)
- **RB-1:** Azure / Foundry before UPGRADE-M26
- README predictive-maintenance wording (CR-4)

## Known constraints

- Synthetic data only; fault outputs under `.generated/` per CR-2
- Tracked `data/raw/` unchanged
- Use `make ingest-ci` in CI/automation; `make ingest` refreshes tracked `reports/` and breaks `validate-genai` until portfolio restore
- Python 3.11.x enforced

## Next milestone

**UPGRADE-M05** — Leakage-safe anomaly features — **NO-GO** until M04 accepted.

**Required reading:**

1. [upgrade-m04-evidence.md](./upgrade-m04-evidence.md) (M04A section)
2. [decisions/cr-2-data-regeneration-policy.md](./decisions/cr-2-data-regeneration-policy.md)
3. [docs/domain/label-semantics-and-leakage.md](../domain/label-semantics-and-leakage.md)
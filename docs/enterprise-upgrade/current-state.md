# Enterprise Upgrade — Current State

_Last updated: UPGRADE-M03 implementation pass._

## Baseline

| Field | Value |
| --- | --- |
| Last accepted implementation milestone | **UPGRADE-M02A** (documentation); **UPGRADE-M03** implemented locally pending review |
| Accepted baseline commit | `3477334` (`34773340d045d125702ae467be3d2e6660d552cc`) |
| Hosted CI evidence (baseline) | GitHub Actions run **47431525387** — SUCCESS |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M03** — Industrial domain contracts (Brief M02).

**Status:** Implementation complete locally; **awaiting coordinator approval** before commit and before authorising M04.

**Mode:** Code + tests + docs — **no commit/push**.

## Completed upgrade artefacts (M00–M03)

- M00 / M00B assessments (external downloads; not duplicated in repo)
- `docs/enterprise-upgrade/upgrade-m01-evidence.md`
- M02 governance set + `AGENTS.md` + versioned master brief
- `docs/enterprise-upgrade/upgrade-m02-evidence.md` / M02A assurance
- **UPGRADE-M03:** `src/manufacturing_intelligence/domain/`, contract tests, `upgrade-m03-evidence.md`

## Outstanding work

- Coordinator sign-off on **UPGRADE-M03**
- **CR-2:** explicit `data/raw` regeneration policy **required before UPGRADE-M04**
- **RB-1:** Azure / Microsoft Foundry authorisation before UPGRADE-M26 live work
- README predictive-maintenance wording (CR-4)

## Known constraints

- Synthetic data only; no production OT/IT
- Foundry/cloud milestones **BLOCKED** until explicit approval
- Manual commit/push by coordinator
- Python 3.11.x enforced (`requires-python >=3.11,<3.12`)

## Next milestone

**UPGRADE-M04** — Synthetic fault injection and failure entities (Brief M03) — **NO-GO** until M03 accepted and CR-2 resolved.

**Required reading for next session:**

1. This file
2. [upgrade-m03-evidence.md](./upgrade-m03-evidence.md)
3. [docs/domain/industrial-entity-contracts.md](../domain/industrial-entity-contracts.md)
4. [implementation-governance.md](./implementation-governance.md) — Gate 0 / CR-2

## Vertical slice reminder (Release 1)

Target **UPGRADE-M11:** telemetry → ingestion → KPIs → anomaly → validated failure risk → grounded diagnosis → human-reviewed maintenance proposal — see [capability-architecture.md](./capability-architecture.md).
# Enterprise Upgrade — Current State

_Last updated: UPGRADE-M02A assurance pass._

## Baseline

| Field | Value |
| --- | --- |
| Last accepted implementation milestone | **UPGRADE-M01B** (implementation); **UPGRADE-M02** documentation (**Conditional GO**) |
| Accepted baseline commit | `730cc98` (`730cc9855a9fcaeadbd6d4d6fe0db31b6175d591`) |
| Hosted CI evidence | GitHub Actions run **47427534166** — SUCCESS |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M02A** — Final roadmap assurance (documentation corrections only).

**UPGRADE-M02** status: **Conditional GO** (coordinator); governance docs in place; **awaiting M02A sign-off** to authorise implementation.

**Mode:** Documentation only — **no commit/push**.

## Completed upgrade artefacts (M00–M02)

- M00 / M00B assessments (external downloads; not duplicated in repo)  
- `docs/enterprise-upgrade/upgrade-m01-evidence.md`  
- M02 governance set + `AGENTS.md` + versioned master brief (see `upgrade-m02-evidence.md` / M02A)  
- Engineering baseline: `uv.lock`, `.python-version`, `docs/engineering/development-environment.md`

## Outstanding work

- Coordinator sign-off on **M02A** assurance  
- **UPGRADE-M03** implementation (domain contracts) — **not started** (NO-GO until M02A accepted)  
- **CR-2:** explicit `data/raw` regeneration policy **required before UPGRADE-M04**  
- **RB-1:** Azure / Microsoft Foundry authorisation before UPGRADE-M26 live work  
- README predictive-maintenance wording (CR-4)

## Known constraints

- Synthetic data only; no production OT/IT  
- Foundry/cloud milestones **BLOCKED** until explicit approval  
- Manual commit/push by coordinator  
- Python 3.11.x enforced (`requires-python >=3.11,<3.12`)

## Next milestone

**UPGRADE-M03** — Industrial domain contracts (Brief M02).

**Required reading for next session:**

1. This file  
2. [enterprise-upgrade-roadmap.md](./enterprise-upgrade-roadmap.md) — M03 row  
3. [implementation-governance.md](./implementation-governance.md)  
4. [docs/engineering/data-contracts.md](../engineering/data-contracts.md)

## Vertical slice reminder (Release 1)

Target **UPGRADE-M11:** telemetry → ingestion → KPIs → anomaly → validated failure risk → grounded diagnosis → human-reviewed maintenance proposal — see [capability-architecture.md](./capability-architecture.md).
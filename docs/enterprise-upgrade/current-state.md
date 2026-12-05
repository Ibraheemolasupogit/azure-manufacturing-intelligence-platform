# Enterprise Upgrade — Current State

_Last updated: UPGRADE-M06D coverage aggregation remediation (awaiting coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Authorised implementation baseline | **25e83a8** (hosted CI **47472336744** SUCCESS) |
| Last accepted implementation milestone (coordinator) | **UPGRADE-M03** (`7a0dfc1`) |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M06 / M06A / M06B / M06C / M06D** — Industrial streaming (accepted) + historical evidence isolation + pytest-cov subprocess isolation (Brief M05–M06).

**Status:** M06D complete locally — **awaiting coordinator approval**. **No commit/push.**

**Prerequisite:** UPGRADE-M05 local closure at baseline `25e83a8`.

**Mode:** Code + tests + docs + CI targets for M06 streaming pipeline.

## Completed upgrade artefacts (M00–M06 local work)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03:** industrial domain contracts
- **UPGRADE-M04 / M04A–C:** fault simulation, CR-2 — `upgrade-m04-evidence.md`
- **UPGRADE-M05 / M05A / M05B:** features, anomaly, assurance — `upgrade-m05-evidence.md`
- **UPGRADE-M06:** `manufacturing_intelligence.industrial_streaming`, medallion manifests, CI profile — `upgrade-m06-evidence.md`

## M06 capability snapshot

| Area | Local status |
| --- | --- |
| Event contract `1.0.0` | Implemented |
| Simulator (replay/faults) | Implemented |
| Bronze / silver / gold | Implemented under `.generated/` |
| Checkpoint + resume | Implemented (M06B: source/replay/contract fingerprints) |
| M05 telemetry gold product | Implemented |
| Live Azure / Kafka | Not in scope |

## Known constraints

- Synthetic data only; CR-2 — tracked `data/raw/` unchanged
- Use `make ingest-ci` in automation; not `make ingest` on historical paths
- Python 3.11.x enforced
- M07 OEE not started

## Next milestone

**UPGRADE-M07** — OEE and manufacturing KPI engine — blocked on M06 coordinator acceptance.

## Outstanding work

- Coordinator sign-off on **UPGRADE-M06** stack (including M06C isolation and M06D coverage aggregation fix)
- **RB-1:** Azure / Foundry before UPGRADE-M26
# Enterprise Upgrade — Current State

_Last updated: UPGRADE-M05B final acceptance closure (local, awaiting coordinator approval)._

## Baseline

| Field | Value |
| --- | --- |
| Last accepted implementation milestone | **UPGRADE-M03** (`7a0dfc1`) |
| Hosted CI evidence (baseline) | GitHub Actions run **47447004648** — SUCCESS |
| Historical portfolio | Milestones **1–12** complete (documented in `docs/milestones/`) |

## Current milestone

**UPGRADE-M05 / M05A / M05B** — Leakage-safe features, operational anomaly baselines, evaluation assurance, and local acceptance closure (Brief M12–M13).

**Status:** M05B closure complete locally — **awaiting coordinator approval**. **No commit/push.**

**Prerequisite:** M04/M04A–C accepted at baseline `60759c2`.

**Mode:** Code + tests + docs + CI smoke targets validated locally.

## Completed upgrade artefacts (M00–M05 local)

- M00 / M00B assessments (external)
- M01–M02 governance, charter, RTM, AGENTS.md
- **UPGRADE-M03:** industrial domain contracts
- **UPGRADE-M04 / M04A–C:** fault simulation, CR-2, label semantics, validate-all fixes — `upgrade-m04-evidence.md`
- **UPGRADE-M05 / M05A / M05B:** `manufacturing_intelligence.features`, `industrial_anomaly`, leakage and assurance tests, TD-1 operational remediation, acceptance evidence — `upgrade-m05-evidence.md`

## M05B acceptance snapshot

| Gate | Local result |
| --- | --- |
| Tracked portfolio drift | Restored (`reports/data_quality_report.md` ingestion ID only; accidental `make ingest`) |
| `make validate-all` | PASS |
| CI-equivalent smoke (incl. `generate-fault-ci`, `anomaly-evaluation-ci`) | PASS |
| `make quality` | 236 tests, 83% coverage |
| Historical checksums (189 tracked paths) | Unchanged across `validate-all` |

**Model acceptance caveats (not blockers for milestone closure):** weak recall; PR-AUC ≈ positive prevalence (0.75); eight simulated assets; unseen-asset holdout not validated.

## Outstanding work

- Coordinator sign-off on **UPGRADE-M05**
- **RB-1:** Azure / Foundry before UPGRADE-M26
- README predictive-maintenance wording (CR-4)

## Known constraints

- Synthetic data only; fault and anomaly outputs under `.generated/` per CR-2
- Tracked `data/raw/` unchanged
- Use `make ingest-ci` in CI/automation; `make ingest` refreshes tracked `reports/` and breaks `validate-genai` until portfolio restore
- Python 3.11.x enforced

## Next milestone

**UPGRADE-M06** — Streaming simulator and medallion data products — **NO-GO** until M05 accepted.
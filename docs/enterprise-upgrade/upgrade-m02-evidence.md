# UPGRADE-M02 — Manufacturing Charter and Roadmap Reconciliation

## Scope

Documentation and planning only. No application, dependency, pipeline, or historical evidence changes.

## Inputs reviewed

| Input | Path | Status |
| --- | --- | --- |
| Master brief (18 parts, M00–M51) | `~/Downloads/manufacturing-master-brief.txt` → repo copy | Read (structure + Part XIII); verbatim copied |
| M00 initial audit | `~/Downloads/manufacturing-m00-initial-audit.md` | Read (context; not repeated) |
| M00B final assessment | `~/Downloads/manufacturing-m00b-final-assessment.txt` | Read (reconciliation baseline) |
| UPGRADE-M01 evidence | `docs/enterprise-upgrade/upgrade-m01-evidence.md` | Read |
| README | `README.md` | Read |
| Existing roadmap | `docs/roadmap.md` (Hist M1–12) | Referenced |
| Microsoft factory README | `raw.githubusercontent.com/.../factory/README.md` | Fetched read-only |

**Approved baseline commit:** `730cc9855a9fcaeadbd6d4d6fe0db31b6175d591`  
**Hosted CI reference:** run `47427534166` (SUCCESS per coordinator brief)

## Reconciliation methodology

1. Preserved master brief verbatim under `docs/enterprise-upgrade/`.  
2. Mapped all **52** brief milestones M00–M51 to disposition + UPGRADE target in RTM.  
3. Resolved **UPGRADE-M16** / **UPGRADE-M17** as explicit delivery IDs for Brief **M16** (quality ML) and **M17** (CV), not merged into other milestones.  
4. Aligned UPGRADE-M02 with Brief **M01** foundation (charter), diverging from M00 §15 provisional “M02 = anomaly” label — recorded in roadmap departure log.  
5. Sequenced Release 1 vertical slice as **UPGRADE-M11** after M05/M07/M10 minimum.  
6. Recorded Microsoft Factory as pattern source; no upstream code import.

## Coverage results

| Check | Result |
| --- | --- |
| Brief milestones M00–M51 accounted | **52/52** in RTM |
| DS / MLE / AI explicit | Charter § positioning + RTM checklist |
| Shared enterprise capabilities | Capability architecture + RTM |
| Duplicate UPGRADE IDs | None |
| Circular dependencies | None in roadmap sketch |
| M16/M17 gaps in provisional roadmap | **Resolved** (dedicated UPGRADE-M16, M17) |

## Decisions

| ID | Decision |
| --- | --- |
| D-M02-1 | UPGRADE namespace M00–M31 for delivery; brief IDs preserved in RTM |
| D-M02-2 | Hist M1–12 docs immutable; brief credit via CREDITED rows |
| D-M02-3 | Foundry live work remains UPGRADE-M26 **BLOCKED** (RB-1) |
| D-M02-4 | Next implementation: **UPGRADE-M03** after coordinator GO on M02 |
| D-M02-5 | `docs/trade-offs/` created for future ADRs |

## Conflicts (coordinator review)

See RTM: CR-1 rename, CR-2 data/raw regeneration, CR-3 Foundry vs local-first, CR-4 README language.

## Validation

| Command | Result |
| --- | --- |
| `make structure-check` | **Pass** (`scripts/check_structure.py`) |
| `git diff --check` | **Pass** (no staged conflict markers) |
| `git diff reports/ data/ outputs/` | **Empty** (historical evidence untouched) |
| Hosted full CI | Not re-run (documentation-only) |
| Historical `outputs/`, `data/`, `reports/` tracked hashes | Unchanged (no domain edits) |

## Remaining blockers

- Coordinator acceptance of M02 documentation (this milestone).  
- Explicit policy for synthetic data versioning before UPGRADE-M04.  
- Azure/Foundry authorisation before UPGRADE-M26.

## Recommended next milestone

**UPGRADE-M03 — Industrial domain contracts** (Brief M02): extend typed contracts and tests without ingestion behaviour regression.

## GO / NO-GO

| Scope | Verdict |
| --- | --- |
| M02 documentation package complete | **GO** pending coordinator review |
| Implementation M03+ | **NO-GO** until M02 accepted |
| Commit/push | **NO-GO** (not performed this pass) |

## Git status (end of M02 pass)

Expect new/untracked files under `docs/enterprise-upgrade/`, `docs/trade-offs/`, root `AGENTS.md` only; no modifications to historical evidence paths.

---

## UPGRADE-M02A — Final roadmap assurance

**Scope:** Targeted verification and documentation defect correction only (coordinator Conditional GO on M02).

### Checks performed

| # | Check | Result |
| --- | --- | --- |
| 1 | Requirement-level consolidation (52 → 35) | **Pass** — RTM maps every Brief M00–M51; consolidations are Phase/brief-§83 style with per-ID disposition; §5 minimum capability checklist in RTM |
| 2 | Dependency integrity | **Pass after fix** — no cycles; all referenced UPGRADE IDs exist (M00–M31 + M00B/M01A/M01B); prerequisites precede dependents |
| 3 | UPGRADE-M11 vertical slice | **Pass after fix** — see M11 resolution below |
| 4 | Microsoft parent + Factory strategy | **Pass after fix** — parent README facts added; Factory README unchanged |
| 5 | Internal documentation links | **Pass** — relative links in `docs/enterprise-upgrade/` + `AGENTS.md` resolve |
| 6 | Master brief SHA-256 | **Pass** — identical |
| 7 | Secrets / private data scan | **Pass** — no credentials in new docs; brief contains only generic governance text |
| 8 | Git file counts | **Pass** — 11 untracked paths (see below) |
| 9 | `current-state.md` accuracy | **Pass after fix** |
| 10 | `make structure-check` | **Pass** |
| 11 | `git diff --check` | **Pass** |
| 12 | Historical evidence immutability | **Pass** — no diff under `reports/`, `data/`, `outputs/` |

### Defects identified and corrected

| ID | Defect | Correction |
| --- | --- | --- |
| D-M02A-1 | M11 stated optional dependency on **M15/M21** while dependency graph places **M11 → M15 → M21** | Roadmap M11: in-milestone **simulated_grounding_v1** diagnosis + **local_gate_v1** HITL; explicit later upgrade via M15/M21/M23 |
| D-M02A-2 | Factory strategy cited parent URL only; no verified parent-scope table | Added **Parent repository (verified)** section from public root README |
| D-M02A-3 | `current-state.md` still “awaiting M02 acceptance” | Updated for Conditional GO, M02A, CR-2/RB-1, baseline, CI run |

### Traceability coverage

- **52/52** brief milestones in RTM (unchanged).  
- Consolidation to **35 UPGRADE delivery IDs** does not drop brief rows; **CREDITED** hist work + **PLANNED/GAP** targets preserve material scope.

### Dependency integrity summary

- **Circular:** none.  
- **Undefined IDs:** none in roadmap/governance/RTM cross-refs.  
- **Duplicate UPGRADE IDs:** none (35 distinct delivery IDs).  
- **Order:** M04→M10→M11; M11 precedes M15/M21/M23 on the agent-depth chain; ingestion credited via Hist M3.

### M11 prerequisite resolution

| Slice element | At M11 (Release 1 minimum) | Full brief capability (later) |
| --- | --- | --- |
| Governed telemetry | Hist M3 ingestion (Brief M04 credited) + M04 labels | M06 streaming optional |
| Manufacturing KPIs | M07 OEE engine | M40 control tower extensions |
| Leakage-safe anomaly | M05 | — |
| Validated failure prediction | M10 | M19 explainability deepens |
| Grounded fault diagnosis | Citation-mandatory structured artefact over governed evidence (**not** autonomous agent) | M15 RAG v2 → **M21** diagnosis agents (Brief M29–M30) |
| Human-reviewed maintenance proposal | Approve/deny record + proposal packet (**local_gate_v1**) | **M23** enterprise HITL (Brief M33) |

### Master brief checksum

```
SHA-256: bf95781be7f7447980ce1c863c720c35456071853b99189edd00cafc882616fa
~/Downloads/manufacturing-master-brief.txt
docs/enterprise-upgrade/manufacturing-master-brief.txt
```

### Final untracked file list (M02 package, 11 paths)

```
AGENTS.md
docs/enterprise-upgrade/capability-architecture.md
docs/enterprise-upgrade/current-state.md
docs/enterprise-upgrade/enterprise-upgrade-roadmap.md
docs/enterprise-upgrade/implementation-governance.md
docs/enterprise-upgrade/manufacturing-charter.md
docs/enterprise-upgrade/manufacturing-master-brief.txt
docs/enterprise-upgrade/microsoft-factory-integration-strategy.md
docs/enterprise-upgrade/requirements-traceability-matrix.md
docs/enterprise-upgrade/upgrade-m02-evidence.md
docs/trade-offs/README.md
```

(`docs/enterprise-upgrade/upgrade-m01-evidence.md` remains as previously committed at baseline `730cc98`.)

### Remaining blockers

- Coordinator sign-off on **M02A**  
- **CR-2** before UPGRADE-M04  
- **RB-1** before UPGRADE-M26  
- Commit/push not performed

### M02A GO / NO-GO

| Scope | Verdict |
| --- | --- |
| Assurance complete; defects corrected | **GO** (pending coordinator) |
| UPGRADE-M03 implementation | **NO-GO** until M02A accepted |
| Commit/push | **NO-GO** |
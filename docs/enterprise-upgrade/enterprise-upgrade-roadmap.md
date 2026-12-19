# Enterprise Upgrade Roadmap

Reconciles the master brief **M00–M51** (52 milestones, Phases A–G) with **UPGRADE-M##** implementation IDs. Historical **Milestone 1–12** documentation is immutable; new work uses the UPGRADE namespace.

**Authoritative brief:** [manufacturing-master-brief.txt](./manufacturing-master-brief.txt)
**Traceability:** [requirements-traceability-matrix.md](./requirements-traceability-matrix.md)

---

## Roadmap principles

1. Credit implemented brief items (e.g. Brief M04 ≈ Hist M3 ingestion) without re-building.
2. **No enterprise ML or agent claims** until Phase A′ gate (data trust + engineering reproducibility + labelled failure path).
3. **Release 1 vertical slice** (UPGRADE-M11) before Foundry spend.
4. **UPGRADE-M16** and **UPGRADE-M17** explicitly deliver Brief **M16** (quality ML) and **M17** (computer vision)—not folded into other milestones.
5. Consolidation is allowed when brief §83 permits; RTM retains original IDs.

---

## Departure log (material)

| Topic | Original / M00 proposal | Reconciled decision |
| --- | --- | --- |
| First implementation after audit | M00 suggested UPGRADE-M01 = failure labels | **M00B/M01:** reproducibility first (Brief §53, §56); labels in M04/M10 |
| UPGRADE-M02 meaning | M00 §15 = leakage-safe anomaly | **This programme:** M02 = charter + roadmap (Brief M01 foundation) |
| Milestone count | 52 brief milestones | **35 UPGRADE** delivery IDs (M00–M31 incl. M00B, M01A/B) + credited hist work |
| Foundry | Early agent work | **Deferred** to UPGRADE-M26 behind Gate C′ and coordinator auth |
| Repo rename | Brief §1 eventual name | **Deferred** to UPGRADE-M31 portfolio tranche (coordinator) |

---

## Phase 0 — Assessment and engineering baseline

| ID | Brief map | Objective | Deps | Status |
| --- | --- | --- | --- | --- |
| **UPGRADE-M00** | M00 | Independent repository audit | — | **Complete** |
| **UPGRADE-M00B** | M00 | Master brief reconciliation, mypy root-cause | M00 | **Complete** |
| **UPGRADE-M01** | M01 partial, XII | Python 3.11 lock, `uv.lock`, verify-environment | M00B | **Complete** |
| **UPGRADE-M01A** | XII | Pre-commit/uv ruff parity; CI output isolation | M01 | **Complete** |
| **UPGRADE-M01B** | XII | Hosted CI `sys.executable` CLI tests | M01A | **Complete** |
| **UPGRADE-M02** | M01 | Charter, architecture, roadmap, RTM, governance, `AGENTS.md` | M01B | **Complete** (Conditional GO; M02A assurance) |

**Gate 0:** M02 accepted in principle → authorise **UPGRADE-M03** implementation after M02A sign-off.

---

## Phase A′ — Trustworthy industrial foundation (Brief Phase A gaps)

| ID | Brief map | Objective | Key deliverables | Acceptance gate | Execution |
| --- | --- | --- | --- | --- | --- |
| **UPGRADE-M03** | M02 | Industrial domain contracts | Extended schemas, contract tests, `docs/engineering/data-contracts.md` updates | Contract tests pass; no ingestion regression | Local |
| **UPGRADE-M04** | M03, §16 | Synthetic fault injection & failure entities | Generator config, reliability tables, manifest policy doc | Deterministic scenarios + coordinator data-version sign-off if `data/raw` changes | Local |
| **UPGRADE-M05** | M12–M13 | Leakage-safe features & anomaly baselines | Shared feature utilities; rolling IF/z-score; TD-1 remediated | Leakage tests; anomaly labelled `operational` vs `batch_diagnostic` | Local |
| **UPGRADE-M06** | M05–M06 | Streaming simulator & medallion data products | Replay/dedup module; bronze/silver/gold naming | Replay tests; no tracked portfolio mutation in CI profile | Local |
| **UPGRADE-M07** | M07 | OEE & manufacturing KPI engine | KPI module, unit-tested OEE formulas | Formula tests vs reference cases; manifests | Local |

**Gate A′ (Brief Phase A):** Generation, ingestion, KPIs, features trustworthy — **then** enterprise ML narrative.

---

## Phase B′ — Data Science depth (Brief Phase B)

| ID | Brief map | Objective | Acceptance | Execution |
| --- | --- | --- | --- | --- |
| **UPGRADE-M08** | M08 | Industrial EDA framework | Reproducible study templates + tests | Local |
| **UPGRADE-M09** | M11, M15 | Reliability / survival / RUL pilot | Survival metrics on synthetic failure times | Local |
| **UPGRADE-M12** | M10 | Experimentation & causal case studies | Documented case study + limitations | Local |

*Brief M09 SPC credited to Hist M6 — no duplicate UPGRADE build.*

**Gate B′:** Demonstrable DS depth independent of GenAI (Brief §78).

---

## Phase C′ — Industrial ML (Brief Phase C)

| ID | Brief map | Objective | Acceptance | Execution |
| --- | --- | --- | --- | --- |
| **UPGRADE-M10** | M14 | Validated failure-risk models | PR-AUC, calibration vs heuristic; chronological holdout | Local |
| **UPGRADE-M16** | **M16** | Structured quality prediction ML | Leakage-safe defect classifiers; held-out metrics | Local |
| **UPGRADE-M17** | **M17** | Industrial computer vision pilot | Synthetic inspection set + baseline model metrics | Local |
| **UPGRADE-M18** | M18 | Forecasting extension (incl. energy) | Extended series + evaluation artefacts | Local |
| **UPGRADE-M19** | M19 | Explainability & uncertainty | Calibration/error analysis for M10/M16 | Local |

*Brief M18 core demand forecasting **credited** to Hist M4 — M18 extends scope.*

**UPGRADE-M11 — Release 1 vertical slice** (Brief §84, M47 precursor) — **implemented locally (awaiting coordinator review)**

| Field | Content |
| --- | --- |
| **Brief map** | Release 1 journey; partial M29–M30, M33 |
| **Objective** | End-to-end: telemetry → ingestion → KPIs → anomaly → **validated failure** → diagnosis artefact → **human-reviewed** maintenance proposal |
| **Dependencies** | Governed batch telemetry: **Hist M3 ≈ Brief M04** (ingestion, credited) + **M04** (failure labels) + **M05** (leakage-safe anomaly) + **M07** (KPIs) + **M10** (validated failure model). Does **not** require M15/M21/M23. |
| **Deliverables** | `docs/enterprise-upgrade/vertical-slice-evidence.md`, integrated make target or documented runbook, tests |
| **Bounded diagnosis (M11)** | **Structured fault-diagnosis artefact** with mandatory citations to governed outputs (KPI, anomaly, failure scores, maintenance thresholds/docs). Implemented as deterministic or rules-assisted assembly over the evidence catalogue — **`capability_status: simulated_grounding_v1`**, not Brief M29/M30 agents. |
| **Bounded human review (M11)** | **Maintenance proposal packet** + immutable **approval record** (approve/deny/edit + reviewer id + timestamp) stored as manifest/JSON evidence — **`hitl_status: local_gate_v1`**, not full Brief M33 orchestration. |
| **Later upgrades** | **M15** embedding RAG replaces keyword-only retrieval; **M21** fault-diagnosis **agents**; **M23** enterprise HITL policy engine. |
| **Gate** | Single reproducible demo path; capability labels honest |
| **Execution** | Local only |

**Gate C′ (Brief §79):** Principal ML workloads with held-out metrics before production-style claims.

---

## Phase D′ — Simulation and optimisation (Brief Phase D)

| ID | Brief map | Objective | Acceptance | Execution |
| --- | --- | --- | --- | --- |
| **UPGRADE-M14** | M20–M24 | DES, hybrid models, digital twin foundation, scheduling, supply/energy | Constraint validation; simulation labelled non-measured | Local |

*Brief M24 inventory core **credited** to Hist M5 — M14 adds energy & formal optimisation.*

**Gate D′:** Hard constraints satisfied; simulation distinguished from live outcomes (Brief §80).

---

## Phase E′ — GenAI and manufacturing agents (Brief Phase E)

| ID | Brief map | Objective | Approval | Execution |
| --- | --- | --- | --- | --- |
| **UPGRADE-M15** | M25–M26 | Versioned knowledge base + grounded RAG v2 | Citation/abstention tests | Local |
| **UPGRADE-M20** | M27–M28 | Deterministic tools + Factory reference scenarios | Tool contract tests; TireForge alignment doc | Local |
| **UPGRADE-M21** | M29–M30 | Anomaly interpretation + fault diagnosis agents (local) | Grounding eval set | Local |
| **UPGRADE-M22** | M31–M32 | Maintenance planning + multi-agent orchestration | Bounded workflow tests | Local |
| **UPGRADE-M23** | M33 | Human approval & industrial safety | Deterministic approve/deny tests | Local |
| **UPGRADE-M24** | M34 | Agent evaluation & red teaming | Repeatable eval harness | Local |
| **UPGRADE-M26** | M35 | Microsoft Foundry provider integration | SDK smoke + **live** validation | **BLOCKED** — coordinator + subscription |

**Gate E′ (Brief §81):** Grounded reasoning, tools, abstention, HITL — **before** M26 live.

---

## Phase F′ — Production-style engineering (Brief Phase F)

| ID | Brief map | Objective | Approval | Execution |
| --- | --- | --- | --- | --- |
| **UPGRADE-M13** | M36–M38 | MLOps: registry, inference APIs, drift/retrain demos | Promotion logic tests | Local |
| **UPGRADE-M25** | M39 | AgentOps / distributed tracing patterns | Trace artefacts (local or App Insights if authorised) | Local; cloud optional |
| **UPGRADE-M27** | M40–M41 | Control tower + ERP/MES/CMMS/**MCP sim** adapters | Reproducible viz + adapter contracts | Local |
| **UPGRADE-M28** | M42 | Azure IaC validation | `terraform validate` / bicep build in CI | Local |
| **UPGRADE-M29** | M43 | Cloud security & governance depth | Threat model doc + control mapping | Local |
| **UPGRADE-M30** | M44–M46 | Controlled deploy gate, perf/reliability, FinOps | **M44 live:** explicit auth; teardown verified | M44 gated |

*Hist M10–M11 provide **partial credit** for M40/M42.*

**Gate F′ (Brief §82):** Integrated local implementation; cloud accurately classified.

---

## Phase G′ — Enterprise acceptance (Brief Phase G)

| ID | Brief map | Objective | Acceptance |
| --- | --- | --- | --- |
| **UPGRADE-M31** | M47–M51 | E2E demos, enterprise audit, business value, portfolio index, release GO/NO-GO | Defect register; role indexes; versioned release evidence |

---

## Dependency sketch (critical path)

```text
M01 → M02 → M03 → M04 → M05 → M07 ─┐
                      └→ M06 ───────┤
Hist M3 ingestion (Brief M04 credited) ─┘
M04 → M10; M05 + M07 + M10 → M11 (vertical slice; in-milestone diagnosis + HITL v1)
M10 → M19; M04 → M09
M11 → M15 → M20 → M21 → M22 → M23 → M24   (agent/RAG depth after slice)
M10 → M16; separate track → M17
M13 parallel after Gate C′
M26 ⊥ (blocked) until Gate E′ + RB-1
M31 depends on programme completeness targets
```

No circular dependencies: agents (E′) depend on ML gates (C′); cloud (M26/M30) depend on governance gates.

---

## Evidence requirements (all implementation milestones)

Each UPGRADE implementation milestone must add or update:

- `docs/enterprise-upgrade/upgrade-mNN-evidence.md` (inputs, methodology, validation, git status, GO/NO-GO)
- Tests and manifests per domain pattern
- Explicit **implemented / simulated / planned** labelling in user-facing docs when behaviour changes

---

## Approval boundaries

| Action | Approval |
| --- | --- |
| Commit / push | Coordinator (manual) unless delegated |
| `data/raw` regeneration | Coordinator + documented version policy |
| Azure/Foundry resources | Coordinator + FinOps (UPGRADE-M26, M30 M44) |
| Dependency version bumps | Per-milestone scope only; lockfile refresh in M01 tradition |

---

## Context-reset checkpoints

After: **M02** (governance docs), **M11** (vertical slice), **M26** (pre-cloud spend).

---

## Current status summary

| Phase | Status |
| --- | --- |
| 0 | M00–M02 complete (M02 Conditional GO); **M02A assurance** recorded |
| A′–G′ | Planned; see RTM for per-brief-milestone disposition |

**Recommended next implementation milestone:** **UPGRADE-M03** (domain contracts) after M02 coordinator GO.
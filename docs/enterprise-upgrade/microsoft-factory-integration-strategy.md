# Microsoft Factory Integration Strategy

Integrates learnings from **[Microsoft FrontierWeekHack — factory](https://github.com/microsoft/FrontierWeekHack/tree/main/factory)** and the **[parent repository](https://github.com/microsoft/FrontierWeekHack/tree/main)** without treating sample code as production components.

**Verified upstream scope (factory README, fetched 2025-12):**

- **Scenario:** TireForge Industries — five machines (`MX-001` … `IS-005`) with temperature, pressure, vibration, RPM.  
- **Mission:** Detect anomalies → diagnose faults → consolidated health report.  
- **Challenge order:** Setup (Foundry deploy) → Build agents → Monitor (App Insights) → Evaluate (LLM-as-judge) → Production workflow / orchestration.  
- **Key pattern:** `check_thresholds` tool grounds anomaly agent in machine specs.

This document does **not** assert unpublished upstream file paths or SDK versions beyond public README content.

---

## Parent repository (verified)

**Source:** [FrontierWeekHack root README](https://github.com/microsoft/FrontierWeekHack/tree/main) (fetched 2025-12).

| Verified fact | Relevance to this portfolio |
| --- | --- |
| **Level 3: Architect** code-first path; Microsoft Foundry SDK | Aligns UPGRADE-M26+ gating; local stubs before subscription |
| **Same 5-challenge lifecycle** across scenarios (Setup → Build → Monitor → Evaluate → Workflow) | Mirrors Phase E′ sequencing (M20–M25) |
| Three scenarios: **Factory**, Claims, Call Center; shared pedagogy | **Factory/TireForge** is the manufacturing alignment; parent is **not** a manufacturing SDK |
| Prerequisites: Azure subscription, Contributor + Foundry User, Python 3.10+, Azure CLI | Explains RB-1 blocker for live milestones |
| Docs hub: `microsoft.github.io/FrontierWeekHack` | External reference only |

**Reuse from parent:** challenge ordering, observability/eval/orchestration **concepts**, SDK documentation links.  
**Do not reuse without licence review:** scenario code, deploy scripts, subscription-scoped provisioning.

---

## Relevant industrial scenarios

| Factory lab scenario | Local portfolio alignment | Integration stance |
| --- | --- | --- |
| Threshold-based anomaly detection | `maintenance/thresholds.py` (deterministic, no LLM) | **Reimplement** tool contract compatible with future agents |
| Fault diagnosis from patterns | Deterministic GenAI templates | **Replace** with grounded RAG + structured diagnosis (UPGRADE-M21) |
| Multi-agent health report | Monitoring + dashboard aggregates | **Extend** via orchestration milestone |
| Evaluation dataset + regression | `genai/evaluation.py` (small) | **Expand** toward factory eval discipline (UPGRADE-M24) |
| App Insights tracing | Not implemented | **Local trace first** (UPGRADE-M25); cloud optional behind gate |

---

## Reusable architectural patterns (not code copy)

1. **Tool-grounded detection before free-form diagnosis** — aligns with brief §81 and TD-2.  
2. **Build → monitor → evaluate → deploy** sequencing — reflected in [enterprise-upgrade-roadmap.md](./enterprise-upgrade-roadmap.md) Phase E′.  
3. **Human-in-the-loop for critical maintenance actions** — UPGRADE-M23.  
4. **Confidence thresholds and escalation** — agent policy design for M22+.  

---

## Integration boundaries

| Include | Exclude without approval |
| --- | --- |
| Pattern documentation, eval scenarios, tool schemas | Copy-paste of subscription-bound deploy scripts |
| Optional parallel TireForge machine catalog | Forcing TireForge schema to replace `MACH-*` without migration plan |
| Attribution in docs and THIRD_PARTY notices when code is adapted | Merging incompatible licences without review |
| Local Foundry-**compatible interfaces** (stubs) | Live Foundry calls (UPGRADE-M26) |

**Schema boundary:** Local synthetic data uses `MACH-*` taxonomy today. UPGRADE-M20 defines **mapping** between TireForge IDs and platform assets — not blind overwrite.

---

## Existing repository capabilities

- Governed ingestion and equipment-health pipelines (Hist M3/M7).  
- Threshold analysis and heuristic risk scoring (interim until UPGRADE-M10).  
- Deterministic GenAI evidence path (Hist M9) — **simulated** grounding.  
- Azure architecture mapping including Foundry **reference** (Hist M11).

---

## Planned extensions

| UPGRADE | Factory alignment |
| --- | --- |
| M20 | Local `check_thresholds` tool API + TireForge scenario replay on synthetic data |
| M21 | Anomaly + fault agents (local runtime) |
| M24 | Systematic eval set inspired by Challenge 3 |
| M25 | Trace model inspired by Challenge 2 (local OpenTelemetry or optional App Insights) |
| M26 | Foundry SDK parity with upstream lab — **coordinator + subscription** |

---

## Attribution and licensing

- Microsoft FrontierWeekHack is **separate upstream IP** (Microsoft).  
- Preserve provenance in documentation; add licence/NOTICE entries **before** importing any upstream source files.  
- Portfolio engineering remains **original implementation** on the governed local data plane.

---

## Safety and evaluation requirements

- No agent milestone closes without: grounded citations or tool traces, abstention cases, and regression eval.  
- Factory’s warning on hallucinated diagnoses applies directly: maintenance proposals require **UPGRADE-M23** approval records.  
- Live multi-agent workflows require **UPGRADE-M24** red-team pass before M26 cloud exposure.

---

## Distinction: Microsoft samples vs portfolio engineering

| Microsoft factory lab | This repository |
| --- | --- |
| Subscription-scoped Foundry deploy | Local-first synthetic evidence |
| TireForge-specific mock tools | Extensible industrial contracts + manifests |
| Hackathon time-box | Milestone gates + CI validators |
| Demonstrates agent UX | Targets enterprise evidence + DS/MLE depth |

Success is **conceptual alignment and eval discipline**, not byte-identical reproduction.
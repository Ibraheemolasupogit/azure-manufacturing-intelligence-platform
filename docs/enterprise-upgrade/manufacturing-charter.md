# Manufacturing Platform Charter

**Repository:** `azure-manufacturing-intelligence-platform`  
**Charter version:** UPGRADE-M02 (documentation baseline)  
**Authoritative scope:** [manufacturing-master-brief.txt](./manufacturing-master-brief.txt) (verbatim reference)  
**Historical portfolio:** Milestones 1–12 (immutable documentation under `docs/milestones/`)

---

## Mission

Evolve this repository into a **single flagship enterprise manufacturing intelligence platform** that connects industrial telemetry and governed data to **measurable operational decisions** across Data Science, Machine Learning Engineering, and AI Engineering—without fragmenting into disconnected demos.

The platform answers: *How would you design, implement, validate, deploy, and operate an enterprise AI/ML system that improves manufacturing productivity, equipment reliability, product quality, supply-chain resilience, and engineering decision-making?*

---

## Industrial business context

The reference scenario is a **multi-site manufacturing enterprise** (synthetic-only data) with production lines, equipment health telemetry, quality inspections, inventory and suppliers, and maintenance operations. Narrative alignment with **TireForge Industries** (Microsoft FrontierWeekHack factory lab) is a **planned extension**, not a replacement for the existing `MACH-*` synthetic catalog.

Business problems addressed:

- Fragmented operational data blocking constraint identification and risk anticipation  
- Equipment degradation and unplanned downtime  
- Quality drift and defect risk  
- Supply-chain and inventory exposure  
- Slow, inconsistent engineering and maintenance decisions  

All portfolio evidence today is **local-first, synthetic, and non-production**. Live plant, customer, or employee data must never enter the repository.

---

## Target users and stakeholders

| Stakeholder | Primary needs |
| --- | --- |
| Plant managers / production supervisors | OEE, throughput, downtime, plan adherence |
| Maintenance engineers | Failure risk, diagnostics, work proposals |
| Quality managers | SPC, capability, defect patterns |
| Supply-chain / inventory analysts | Shortage risk, supplier exposure |
| Data scientists | Statistics, reliability, experimentation, optimisation |
| ML engineers | Leakage-safe training, MLOps, serving, drift |
| AI / agentic engineers | Grounded RAG, tools, agents, evaluation, safety |
| Architects / governance | Azure mapping, security, FinOps, evidence integrity |
| Hiring managers / reviewers | Role-specific evidence indexes (future M50) |

---

## Strategic objectives

1. **Preserve** repository identity, git history, and Milestones 1–12 evidence.  
2. **Close gaps** against the master brief (Parts I–XVIII) with labelled outcomes: implemented, simulated, planned, design-only, blocked.  
3. **Balance** DS, MLE, and AI Engineering depth on one shared data foundation.  
4. **Deliver** an early integrated vertical slice (Release 1 in brief §84) before broad agent or cloud work.  
5. **Maintain** local reproducibility; no live cloud spend without explicit coordinator authorisation.  
6. **Integrate** Microsoft FrontierWeekHack **patterns** with attribution—not blind code merge.

---

## Scope and exclusions

### In scope (programme)

- Industrial data foundation (batch + simulated streaming), KPIs, applied statistics, industrial ML, simulation/optimisation pilots, GenAI/agents (local then gated cloud), MLOps/AgentOps, Azure reference engineering, enterprise acceptance artefacts.  
- UPGRADE milestones documented in [enterprise-upgrade-roadmap.md](./enterprise-upgrade-roadmap.md).

### Explicit exclusions (unless coordinator approves)

- Repository rename (eventual name in brief §1 is **deferred**).  
- Live Azure deployment, Foundry subscription usage, or MCP production endpoints.  
- Real OT/IT connectivity, production Power BI/Fabric publishing, or external LLM calls in portfolio evidence runs.  
- Replacing historical Milestone 1–12 manifests or regenerating tracked `data/raw/` without a **data versioning policy**.

---

## DS / MLE / AI Engineering positioning

| Pillar | Mandate | Current repo posture | Upgrade direction |
| --- | --- | --- | --- |
| **Data Science** | Statistics, SPC, reliability, forecasting, simulation, OR, decision intelligence | Partial: SPC, forecasting, inventory scenarios; gaps in OEE, survival, DOE | Phase B′ milestones (UPGRADE-M07–M09, M12) |
| **ML Engineering** | Features, leakage discipline, PdM, RUL, CV, quality ML, registry, serving, drift | Partial: chronological forecasting; heuristic maintenance; TD-1 IF in-sample | Phase C′ (UPGRADE-M05, M10, M16–M19, M13) |
| **AI Engineering** | Knowledge base, RAG, tools, agents, HITL, eval, Foundry/MCP | Simulated: deterministic GenAI only | Phase E′ after Gate C′ (UPGRADE-M15, M20–M26) |

All pillars **consume the same governed data plane** (`data/raw` → `data/interim` → domain `outputs/`).

---

## Success criteria

Programme success (not single-milestone):

- Every master-brief milestone **M00–M51** has disposition and target UPGRADE mapping ([requirements-traceability-matrix.md](./requirements-traceability-matrix.md)).  
- Release 1 vertical slice demonstrates: telemetry → ingestion → KPIs → anomaly → **validated** failure risk → grounded diagnosis artefact → **human-reviewed** maintenance proposal.  
- Principal ML workloads have held-out metrics and calibration evidence (brief Phase C gate).  
- Agent workflows demonstrate grounding, abstention, tool contracts, and approval boundaries before cloud agents (brief Phase E gate).  
- Portfolio claims match engineering docs (address TD-4 README overclaim).

---

## Engineering principles

1. **Inspect → bounded milestone → implement → test → review → evidence → stop** (brief §76).  
2. **Manifest + lineage + `validate-existing-run`** for every pipeline domain.  
3. **Chronological, leakage-safe** evaluation for time-series and failure modelling.  
4. **CI isolation**: mutating runs under `.generated/ci/` only (UPGRADE-M01A).  
5. **Python 3.11.x** engineering baseline with `uv.lock` (UPGRADE-M01).  
6. **No silent scope reduction** versus the master brief; consolidations retain traceability.  
7. **Minimal diff** per milestone; no drive-by refactors.

---

## Governance and safety

- Milestone lifecycle and gates: [implementation-governance.md](./implementation-governance.md).  
- Manual **commit and push** by coordinator unless explicitly delegated.  
- **Cloud authorisation** required for UPGRADE-M26+ live Foundry/Azure (RB-1).  
- Agent safety: deterministic guardrails today; expanded HITL and red-team milestones planned.  
- Synthetic-data boundary: [docs/release/synthetic-data-boundary.md](../release/synthetic-data-boundary.md).

---

## Business-value proposition

The platform demonstrates **evidence-backed industrial intelligence**: deterministic pipelines, tests, manifests, and honest limitation indexes—suitable for technical interviews across DS, MLE, and AI roles from one repository. Business value evidence progresses from **synthetic KPI deltas and scenario analyses** (M49) to explicitly labelled **non-causal** narratives until experimentation milestones (Brief M10) justify stronger claims.

---

## Related documents

| Document | Purpose |
| --- | --- |
| [capability-architecture.md](./capability-architecture.md) | Target capability layout |
| [enterprise-upgrade-roadmap.md](./enterprise-upgrade-roadmap.md) | Sequenced delivery |
| [microsoft-factory-integration-strategy.md](./microsoft-factory-integration-strategy.md) | FrontierWeekHack boundaries |
| [current-state.md](./current-state.md) | Session continuation |
| [AGENTS.md](../../AGENTS.md) | Coding-agent operations |
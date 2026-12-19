# Capability Architecture

Maps the **target** enterprise manufacturing intelligence platform. Distinguishes **existing** (Milestones 1–12 + UPGRADE-M01), **augment**, **replace/refactor**, and **planned**.

Authoritative capability list: master brief Parts IV–XI. Charter: [manufacturing-charter.md](./manufacturing-charter.md).

---

## Industrial domain architecture

```mermaid
flowchart TB
  subgraph sites [Multi-site manufacturing]
    PLANTS[Plants / lines / assets]
    OT[Synthetic telemetry and events]
    IT[ERP/MES/CMMS adapters planned]
  end
  subgraph foundation [Shared data foundation]
    RAW[data/raw synthetic zones]
    ING[Governed ingestion and DQ]
    MED[Medallion bronze/silver/gold planned]
    FEAT[Leakage-safe feature store planned]
  end
  subgraph intel [Intelligence layers]
    DS[Data Science analytics]
    MLE[Industrial ML]
    SIM[Simulation and optimisation planned]
    AI[GenAI and agents]
  end
  subgraph ops [Enterprise operations]
    MLOPS[MLOps lifecycle planned]
    AGOPS[AgentOps and tracing planned]
    GOV[Security and governance]
    AZ[Azure reference IaC]
  end
  PLANTS --> OT --> RAW --> ING --> MED --> FEAT
  FEAT --> DS & MLE & SIM
  DS & MLE & SIM --> AI
  MLE --> MLOPS
  AI --> AGOPS
  ING & MLOPS & AGOPS --> GOV
  GOV --> AZ
```

**Existing:** Multi-plant `MACH-*` entities in synthetic generators; batch ingestion to `data/interim/accepted|quarantine`.
**Target:** Asset hierarchies aligned with optional TireForge `MX-*` catalog; streaming replay layer; named data products (Brief M06).

---

## Shared data foundation

| Component | Existing | Target |
| --- | --- | --- |
| Synthetic generation | Seven domains, manifests, schema metadata (Hist M2) | Fault injection, reliability entities, energy/CV datasets (UPGRADE-M04+) |
| Ingestion / DQ | Rule codes, quarantine, relationships (Hist M3 ≈ Brief M04) | Contract DSL extension (UPGRADE-M03) |
| Medallion zones | Conceptual raw/interim/outputs | Explicit bronze/silver/gold products (UPGRADE-M06) |
| Streaming | Design references only | Local Event Hub **simulator** with dedup/late events (UPGRADE-M06) |
| Feature platform | Per-domain frames | Shared point-in-time feature store (UPGRADE-M05) |
| Data governance | Ingestion validators; Purview mapping docs | Executable Purview-aligned contracts (UPGRADE-M06, M29) |

---

## Data Science capability architecture

| Capability | Status | Primary modules / evidence |
| --- | --- | --- |
| Applied statistics / EDA | **Implemented (local)** | `industrial_eda` studies + manifest; UPGRADE-M08 |
| SPC / capability | **Implemented** | `quality/control_charts.py`, `capability.py` (Brief M09 ≈ Hist M6) |
| OEE / manufacturing KPIs | **Implemented (local)** | `manufacturing_kpi`; UPGRADE-M07 |
| Release 1 vertical slice | **Implemented (local)** | `industrial_vertical_slice`; UPGRADE-M11 (`simulated_grounding_v1`, `local_gate_v1`) |
| Experimentation / causal | **Implemented (local)** | `industrial_experimentation` synthetic RCT + observational demo; UPGRADE-M12 |
| Reliability / survival | **Implemented (local pilot)** | `industrial_reliability` KM/Weibull/RUL + manifest; UPGRADE-M09 |
| Forecasting | **Implemented** | `forecasting/` (Brief M18 ≈ Hist M4); energy extension later |
| OR / inventory scenarios | **Implemented** | `inventory/policy.py` (deterministic, not MILP service) |
| Simulation / digital twin | Design only | UPGRADE-M14 |
| Decision intelligence | Partial | Reports + dashboard facts |

---

## MLE capability architecture

| Capability | Status | Notes |
| --- | --- | --- |
| Feature engineering | Partial per domain | UPGRADE-M05 unifies leakage tests |
| Anomaly detection | Partial; **TD-1** IF in-sample | UPGRADE-M05 rolling/held-out regimes |
| Failure prediction | Heuristic (`maintenance/scoring.py`); **M10** horizon labels + LR/RF pilot | Compare vs baselines on `.generated/` eval (Brief M14) |
| RUL | Missing | UPGRADE-M09 pilot (Brief M15) |
| Quality defect ML | Risk scores only | **UPGRADE-M16** (Brief M16) |
| Computer vision | Missing | **UPGRADE-M17** (Brief M17) |
| Explainability / calibration | Partial | UPGRADE-M19; maintenance disclaimers exist |
| Training pipelines | In-run sklearn | **M13** local registry + experiment JSON (**implemented**) |
| Serving / edge | Blueprint only | **M13** FastAPI local inference (**implemented**; not production edge) |
| Drift / retrain | Missing | **M13** PSI monitoring + bounded retrain demo (**implemented**) |

Pipeline pattern (preserved): `config → pipeline → manifest/lineage → validate-existing-run → CLI`.

---

## AI Engineering capability architecture

| Capability | Status | Notes |
| --- | --- | --- |
| Knowledge base | Partial catalogue | `genai/evidence.py` → UPGRADE-M15 |
| Grounded RAG | **Simulated** keyword/intent | UPGRADE-M15 embeddings + eval |
| Tools / function calling | Missing | UPGRADE-M20 (`check_thresholds` parity local) |
| Fault diagnosis / maintenance agents | Missing | UPGRADE-M21–M22 (post ML gates) |
| Multi-agent orchestration | Missing | UPGRADE-M22 |
| HITL / approvals | Missing | UPGRADE-M23 |
| Eval / red team | Tiny deterministic set | UPGRADE-M24 |
| Foundry / MCP | **Blocked** live | UPGRADE-M26–M27; local MCP sim in M27 |
| Observability | Manifest health only | UPGRADE-M25 AgentOps patterns |

**Existing GenAI** remains the **shape** reference (`external_model_called: false`).

---

## Integration boundaries

| Boundary | Rule |
| --- | --- |
| Domain pipelines → monitoring → genai → dashboard → architecture → release | Allowed upstream manifest aggregation (Hist spine) |
| Microsoft FrontierWeekHack sample code | **No direct merge**; patterns via [microsoft-factory-integration-strategy.md](./microsoft-factory-integration-strategy.md) |
| Cloud SDKs | Dev dependencies only after gate; runtime calls require M26 authorisation |
| ERP/MES/CMMS | Simulated adapters (Brief M41); no production connectors without approval |

---

## Cross-cutting enterprise capabilities

| Area | Existing | Target |
| --- | --- | --- |
| Azure architecture | Bicep/Terraform reference, ADRs (Hist M11) | Validated template tests (UPGRADE-M28) |
| DevSecOps | GitHub Actions, ruff, mypy, pytest (UPGRADE-M01) | Lockfile policy, optional 3.12 matrix deferred |
| IT/OT security | Policy docs | Threat model execution (UPGRADE-M29) |
| FinOps | Runbook references | Synthetic cost models + teardown gates (UPGRADE-M30) |
| Business value measurement | Weak causal proof | M49 trade-off studies |

---

## End-to-end data and decision flow (Release 1)

**Implemented locally (UPGRADE-M11):**

```text
M04 instrumented_equipment_health.jsonl (CI fault profile)
  → M05 operational_anomaly_scores (batch_diagnostic excluded)
  → M07 manufacturing_kpi machine context (portfolio; may be partial vs fault assets)
  → M10 failure_risk predictions artefact (may be empty in CI eval partition)
  → M11 integrated_evidence_catalogue + structured_fault_diagnosis (simulated_grounding_v1)
  → M11 maintenance_proposal (pending_human_review)
  → optional human_review_ledger (local_gate_v1)
```

**Later depth:** M15/M21 grounded agents; M23 enterprise HITL; M25 control tower dashboard integration.

---

## Existing versus target-state summary

| Layer | Maturity today | Target (programme end) |
| --- | --- | --- |
| Data foundation | Strong batch core | + streaming, contracts, faults, data products |
| Data Science | Moderate | + OEE, reliability, DOE, simulation |
| MLE | Foundational / honest heuristics | + validated PdM, RUL, quality ML, CV, MLOps |
| AI Engineering | Demonstration | + RAG, tools, governed agents, eval, optional Foundry |
| Enterprise ops | Reference architecture | + gated live cloud, FinOps, acceptance audits |

Classification labels (**implemented / simulated / planned / design-only / blocked**) must appear in milestone evidence files.
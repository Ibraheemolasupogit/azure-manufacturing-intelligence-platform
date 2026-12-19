# Requirements Traceability Matrix

Maps **master brief milestones M00–M51** to repository evidence, gaps, **UPGRADE** targets, and disposition.

**Legend — disposition:** `CREDITED` (hist portfolio satisfies core); `PARTIAL`; `GAP`; `PLANNED`; `BLOCKED` (cloud/auth); `COMPLETE` (upgrade doc/audit).

**Hist** = Milestones 1–12. **Source** = manufacturing-master-brief.txt Part XIII unless noted.

| Brief ID | Scope (abbrev.) | Source | Existing implementation | Gap | Target UPGRADE | Expected evidence | Disposition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **M00** | Independent audit | §77 | M00/M00B reports; validate-all history | Formal coordinator sign-off | UPGRADE-M00/M00B | Audit + M00B matrix | COMPLETE |
| **M01** | Charter & foundation | §77 | Hist M1 scaffold; partial docs | Enterprise charter, evidence standards | **UPGRADE-M02** | Charter, governance, AGENTS.md | IN PROGRESS |
| **M02** | Domain contracts | §77 | `domain/`, schemas, M04 `.generated` fault entities | Tracked `data/raw` logical tables; full enterprise entity catalogue | UPGRADE-M03+ | Contract + ingestion binding | **PARTIAL** |
| **M03** | Synthetic ecosystem + faults | §77, §16 | M2 generators; M04 fault/reliability engine (`.generated/`) | Full scenario catalogue at scale; energy/CV; tracked raw merge | UPGRADE-M04+ | Manifests, scenario coverage tests | **PARTIAL** |
| **M04** | Governed ingestion | §77 | Hist M3 ingestion pipeline | Medallion naming | — (core credited) | validate-ingestion | **CREDITED** |
| **M05** | Streaming foundation | §77 | `industrial_streaming` simulator + replay/dedup/late handling | Cloud Event Hubs runtime | UPGRADE-M06 | `test_m06_streaming_medallion.py`; `industrial-streaming-medallion.md` | **IMPLEMENTED (local)** |
| **M06** | Curated data products | §77 | Hist M3 interim zones + M06 bronze/silver/gold under `.generated/` | Lakehouse product deployment | UPGRADE-M06 | `streaming_medallion_manifest.json`; gold telemetry JSONL | **IMPLEMENTED (local)** |
| **M07** | OEE KPI engine | §77 | `manufacturing_kpi` + manifests | Dashboard semantic integration | UPGRADE-M07 | `test_manufacturing_kpi_*.py`; `manufacturing-kpi-engine.md` | **IMPLEMENTED (local)** |
| **M08** | Industrial EDA | §78 | `industrial_eda` + four governed studies | — | UPGRADE-M08 | `test_industrial_eda_statistics.py`; `industrial-eda-framework.md` | **IMPLEMENTED (local)** |
| **M09** | SPC | §78 | Hist M6 `control_charts.py` | — | — | test_quality_pipeline | **CREDITED** |
| **M10** | Experimentation / causal | §78 | `industrial_experimentation` RCT + observational demo | Production causal proof | **UPGRADE-M12** | `upgrade-m12-evidence.md`; `td-m12-causal-identification.md` | **IMPLEMENTED (local)** |
| **M11** | Reliability engineering | §78 | `industrial_reliability` KM/Weibull pilot | Production calibration | **UPGRADE-M09** | `kaplan_meier.json`, cohort manifest | **IMPLEMENTED (local)** |
| **M12** | Feature platform | §79 | Per-domain frames; M05 shared features | Feature store productisation | UPGRADE-M05 | Leakage tests; `industrial-feature-platform.md` | **IMPLEMENTED (local)** |
| **M13** | Anomaly detection | §79 | z-score + IF (TD-1 hist); M05 operational; M05A eval semantics | Portfolio batch diagnostic vs operational | UPGRADE-M05 / M05A | `anomaly_evaluation_report.json` + attrition; TD-1 ADR | **IMPLEMENTED (local)** |
| **M14** | Predictive maintenance ML | §79 | Heuristic `failure_risk_score`; M10 horizon labels + baselines | Supervised validation | UPGRADE-M10 | `failure_risk_evaluation.json`, calibration status; TD-M10 | **IMPLEMENTED (local)** |
| **M15** | RUL | §79 | Conditional survival RUL pilot (no oracle) | Holdout validation at scale | **UPGRADE-M09** | `rul_pilot.json` | **IMPLEMENTED (local pilot)** |
| **M16** | Quality prediction ML | §79 | Quality risk scores | Classifiers on defect labels | **UPGRADE-M16** | Classifier metrics | GAP |
| **M17** | Computer vision | §79 | — | Inspection model | **UPGRADE-M17** | CV eval on synthetic images | GAP |
| **M18** | Manufacturing forecasting | §79 | Hist M4 forecasting | Energy/multi-series extension | UPGRADE-M18 | Extended forecast metrics | **CREDITED** + ext |
| **M19** | Explainability / uncertainty | §79 | Forecast intervals; weights | Failure/quality calibration | UPGRADE-M19 | Calibration plots | PARTIAL |
| **M20** | Discrete-event simulation | §80 | Architecture narrative | DES engine | UPGRADE-M14 | Simulation validation | GAP |
| **M21** | Hybrid engineering models | §80 | — | Hybrid comparison | UPGRADE-M14 | Comparison report | GAP |
| **M22** | Digital twin foundation | §80 | — | Asset graph + state | UPGRADE-M14 | Graph consistency tests | GAP |
| **M23** | Maintenance/production optim | §80 | Maintenance recommendations | Feasible schedules | UPGRADE-M14 | Constraint checks | PARTIAL |
| **M24** | Supply chain / energy | §80 | Hist M5 inventory | Energy datasets/analytics | UPGRADE-M14 | Energy scenario outputs | PARTIAL |
| **M25** | Engineering knowledge base | §81 | genai/evidence catalogue | Versioned KB | UPGRADE-M15 | KB manifest | PARTIAL |
| **M26** | Grounded manufacturing RAG | §81 | Keyword retrieval GenAI | Embeddings + eval | UPGRADE-M15 | RAG eval scores | PARTIAL |
| **M27** | Deterministic tools | §81 | maintenance/thresholds.py | Typed tool API | UPGRADE-M20 | Tool contract tests | PARTIAL |
| **M28** | Factory reference baseline | §81 | M00 Factory mapping | Local TireForge scenarios | UPGRADE-M20 | Scenario parity doc | PLANNED |
| **M29** | Anomaly detection agent | §81 | — | Grounded agent | UPGRADE-M21 | Agent eval set | GAP |
| **M30** | Fault diagnosis agent | §81 | Template GenAI only | Evidence-based agent | UPGRADE-M21 | Diagnosis eval | GAP |
| **M31** | Maintenance planning tools | §81 | Inventory/maintenance outputs | Integrated planning | UPGRADE-M22 | Workflow tests | GAP |
| **M32** | Multi-agent orchestration | §81 | — | Bounded orchestration | UPGRADE-M22 | Recovery tests | GAP |
| **M33** | Human approval / safety | §81 | genai/guardrails.py partial | HITL maintenance workflow | UPGRADE-M23 | Approval audit log tests | GAP |
| **M34** | Agent eval / red team | §81 | genai/evaluation.py tiny set | Adversarial harness | UPGRADE-M24 | Red-team report | PARTIAL |
| **M35** | Foundry integration | §81 | Blueprint only | Live SDK validation | UPGRADE-M26 | SDK smoke (cloud gated) | **BLOCKED** |
| **M36** | MLOps registry | §82 | JSON metadata only | Model registry | UPGRADE-M13 | Registry promotion tests | **IMPLEMENTED (local)** |
| **M37** | Inference APIs | §82 | CLI pipelines | API contracts | UPGRADE-M13 | API tests | **IMPLEMENTED (local)** |
| **M38** | Drift / retrain | §82 | Manifest integrity only | Drift demos | UPGRADE-M13 | Drift scenario evidence | **IMPLEMENTED (local)** |
| **M39** | AgentOps / tracing | §82 | Local monitoring | Trace spans | UPGRADE-M25 | Trace artefacts | GAP |
| **M40** | Dashboards / control tower | §82 | Hist M10 dashboard CSVs | OEE/control tower | UPGRADE-M27 | Enhanced semantic layer | **CREDITED** + ext |
| **M41** | ERP/MES/CMMS/MCP adapters | §82 | — | Simulated adapters | UPGRADE-M27 | Adapter contract tests | GAP |
| **M42** | Azure IaC reference | §82 | Hist M11 infra/* | Validated templates | UPGRADE-M28 | terraform/bicep CI validate | **CREDITED** + ext |
| **M43** | Cloud security / governance | §82 | Policy docs | Executable threat model | UPGRADE-M29 | Threat model doc | PARTIAL |
| **M44** | Controlled Azure deploy | §82 | No deploy | Live validation | UPGRADE-M30 | Deploy evidence (gated) | **BLOCKED** |
| **M45** | Perf / reliability eng | §82 | — | Benchmarks, drills | UPGRADE-M30 | Benchmark report | GAP |
| **M46** | FinOps / readiness | §82 | Cost runbooks refs | Teardown + tagging | UPGRADE-M30 | FinOps checklist | PARTIAL |
| **M47** | E2E demonstrations | §83 | Hist M1–12 chain locally | Full demo polish | UPGRADE-M11, M11A, M31 | `vertical-slice-evidence.md`; CI `make industrial-vertical-slice-ci`; local `make industrial-vertical-slice-release1-local` | **IMPLEMENTED (local Release 1)** |
| **M48** | Independent enterprise audit | §83 | M00/M00B | Formal defect register | UPGRADE-M31 | Audit report | PLANNED |
| **M49** | Business value / trade-offs | §83 | Weak causal narrative | Measured scenarios | UPGRADE-M31 | trade-offs docs | GAP |
| **M50** | Portfolio evidence index | §83 | Hist M12 release catalogues | Role-specific indexes | UPGRADE-M31 | Evidence index | PARTIAL |
| **M51** | Release acceptance | §83 | M12 local release | Versioned GO/NO-GO | UPGRADE-M31 | Release sign-off record | PLANNED |

---

## Non-milestone requirement coverage (minimum checklist)

| Domain (assignment §5) | RTM primary rows | Notes |
| --- | --- | --- |
| DATA SCIENCE | M07–M11, M18, M20–M24, M49 | OEE, reliability, DOE, simulation, OR |
| MLE | M12–M19, M36–M38 | Includes **M16**, **M17** explicit |
| AI ENGINEERING | M25–M35, M39, M41 | Foundry **BLOCKED** until M26 |
| SHARED ENTERPRISE | M04–M06, M40–M46, governance docs | IoT, contracts, Azure, DevSecOps, FinOps |

Full Part I–XII prose requirements: satisfied by charter + capability architecture + brief verbatim file; section-level gaps rolled into rows above.

---

## Coordinator review items (unresolved conflicts)

| ID | Conflict | Proposed handling |
| --- | --- | --- |
| CR-1 | Repository rename (brief §1) vs “do not rename yet” | Defer to UPGRADE-M31; ADR when approved |
| CR-2 | Tracked `data/raw` regeneration for faults | **Resolved** — see `decisions/cr-2-data-regeneration-policy.md`; outputs under `.generated/` |
| CR-3 | Live Foundry vs local-first | UPGRADE-M26 blocked; local agents through M24 |
| CR-4 | README “predictive maintenance” language vs engineering disclaimers | Charter + future README milestone; TD-4 |

---

## Historical milestone cross-reference

| Hist | Brief coverage (primary) |
| --- | --- |
| M1 | M01 partial |
| M2 | M03 partial |
| M3 | **M04** |
| M4 | **M18** |
| M5 | M24 partial |
| M6 | **M09**, M16 partial |
| M7 | M14 partial (heuristic) |
| M8 | M39 partial (local health) |
| M9 | M25–M26 simulated |
| M10 | M40 partial |
| M11 | M42 partial |
| M12 | M50 partial |
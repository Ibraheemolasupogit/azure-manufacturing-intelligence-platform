# TD-M11 — Grounding and human review (Release 1 bounds)

## Decision

Ship Release 1 vertical slice with **deterministic rules-assisted diagnosis** (`simulated_grounding_v1`) and **append-only local reviewer gate** (`local_gate_v1`) instead of deferring the slice until M15/M21/M23 agent and enterprise HITL capabilities exist.

## Rationale

- Charter requires an early integrated demonstration before Foundry spend and deep agent work.
- UPGRADE-M02 resolved M11 → M15 → M21 ordering by bounding in-milestone diagnosis and review semantics.
- Citation-mandatory evidence catalogue reuses validated M05/M07/M10 artefacts without inventing aligned narratives.

## Trade-offs

| Choice | Benefit | Cost |
| --- | --- | --- |
| Rules-assisted vs LLM diagnosis | Reproducible, testable, no API spend | No natural-language root-cause depth |
| local_gate_v1 vs M23 policy engine | Simple hash-bound ledger | No role-based enterprise workflow |
| Strict upstream checksum verification | Tamper detection | Run fails when upstream artefacts regenerated without re-slice |
| Honest partial alignment in CI | No fabricated cross-pipeline timestamps | Demonstration may show missing KPI / failure-risk rows |
| Separate Release 1 local profile (M11A) | Populated KPI/FR journey without heavy CI | Extra configs under `.generated/release1_demo/`; pytest skips without M10A |

## Revisit

- **M15** — RAG v2 evidence retrieval for diagnosis prompts.
- **M21** — Diagnosis agents (Brief M29–M30).
- **M23** — Enterprise HITL orchestration (Brief M33).
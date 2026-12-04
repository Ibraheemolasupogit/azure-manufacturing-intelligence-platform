# Implementation Governance

Governs **UPGRADE-M##** delivery after UPGRADE-M02 charter baseline.

---

## Milestone lifecycle

```text
Coordinator authorises scope
  → Agent reads current-state.md + milestone evidence predecessors
  → Inspect (no drive-by changes)
  → Implement bounded diff
  → make verify-environment && targeted validation
  → upgrade-mNN-evidence.md
  → STOP (no commit unless coordinator requests)
  → Coordinator commit/push → hosted CI review
```

**Documentation-only milestones** (e.g. M02): no domain pipeline edits; structure-check + `git diff --check` only.

---

## GO / NO-GO gates

| Gate | Criteria | Blocks |
| --- | --- | --- |
| **Gate 0** | M02 docs accepted | Implementation M03+ |
| **Gate A′** | M03–M07 acceptance (data + KPI + features) | Enterprise ML claims |
| **Gate B′** | M08/M09/M12 evidence | Skipping DS depth |
| **Gate C′** | M10, M16, M17, M11 vertical slice metrics | Production ML narrative |
| **Gate D′** | M14 constraint validation | OR/simulation production claims |
| **Gate E′** | M15–M24 grounding/HITL eval | M26 Foundry live |
| **Gate F′** | M13/M28 local MLOps + IaC validate | M30 live deploy |
| **Gate G′** | M31 acceptance package | External “enterprise-ready” release |

**NO-GO persists** for: undeployed Azure resources, unapproved spend, silent `data/raw` regeneration, weakening mypy strictness to greenwash CI.

---

## Testing and validation

| Change type | Minimum validation |
| --- | --- |
| Domain pipeline | Unit tests + `make validate-<domain>` + portfolio immutability check when applicable |
| Engineering / lockfile | `make verify-environment`, `make quality` |
| Docs only | `make structure-check`, link spot-check, `git diff --check` |
| CI workflow | Hosted Actions after push (coordinator) |

Do **not** run full redundant `validate-all` on every doc-only edit unless structure or makefile paths change.

---

## Evidence integrity

- Do not modify committed historical milestone outputs under `outputs/`, `data/`, `reports/` except in milestones explicitly authorised to version synthetic data.  
- CI profiles write only under `.generated/ci/`.  
- Each milestone adds `docs/enterprise-upgrade/upgrade-mNN-evidence.md` with: inputs, commands, results, git SHA, blockers.  
- Capability labels: **implemented / simulated / planned / design-only / blocked**.

---

## Security and cloud authorisation

- No Terraform apply, Bicep deploy, Azure subscription operations, or Foundry API keys in repo.  
- **RB-1:** Azure/Foundry milestones require written coordinator approval + FinOps checklist (UPGRADE-M30).  
- Secrets: never commit `.env`, credentials, or real operational data.

---

## Manual commit / push policy

- Agents **do not** `git commit` or `git push` unless the user explicitly requests in the milestone charter.  
- Coordinator reviews diff and hosted CI before closing milestones.

---

## Architecture decision records

- New decisions: `docs/trade-offs/ADR-NNNN-*.md`.  
- Supersede historical ADRs in `outputs/architecture/` only with linkage.  
- Conflicts logged in RTM **Coordinator review** → ADR before implementation.

---

## Trade-off documentation

Significant scope consolidations (brief §83) require:

1. RTM row update with original brief ID preserved.  
2. Short trade-off note in `docs/trade-offs/` or milestone evidence **Decisions** section.

---

## Context management

- **Continuation:** [current-state.md](./current-state.md) — read first each session.  
- **Full brief:** only when milestone scope requires; prefer charter/roadmap/RTM.  
- **Safe reset checkpoints:** after M02, M11, M26 (see roadmap).  
- On context pressure (~70%): finish coherent doc package, update `current-state.md`, stop.

---

## Safe context-reset checkpoints

| After | Persist |
| --- | --- |
| UPGRADE-M02 | This governance set + current-state |
| UPGRADE-M11 | Vertical slice runbook + evidence path |
| UPGRADE-M26 authorisation decision | Cloud auth record (outside git if sensitive) |
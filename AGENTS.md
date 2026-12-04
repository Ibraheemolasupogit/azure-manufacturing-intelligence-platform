# AGENTS.md — Coding Agent Operations

**Mission:** Evolve `azure-manufacturing-intelligence-platform` into an enterprise manufacturing intelligence platform (DS + MLE + AI Engineering) on a **local-first, synthetic** evidence base—without breaking historical Milestones 1–12.

## Read first (in order)

1. [docs/enterprise-upgrade/current-state.md](docs/enterprise-upgrade/current-state.md) — baseline commit, active milestone, next steps  
2. [docs/enterprise-upgrade/manufacturing-charter.md](docs/enterprise-upgrade/manufacturing-charter.md) — scope and principles  
3. [docs/enterprise-upgrade/enterprise-upgrade-roadmap.md](docs/enterprise-upgrade/enterprise-upgrade-roadmap.md) — what to implement next  
4. Authoritative full spec (when needed): [docs/enterprise-upgrade/manufacturing-master-brief.txt](docs/enterprise-upgrade/manufacturing-master-brief.txt)

Do **not** reread entire audit history each session.

## Engineering rules

- Python **3.11.x** only; use `uv sync --frozen --extra dev` / `make install`.  
- Run checks via **Makefile** (`.venv/bin/python`), not bare `python3`.  
- Preserve pipeline pattern: config → pipeline → manifest/lineage → `validate-existing-run`.  
- CI mutates **`.generated/ci/`** only; never overwrite tracked `data/`, `outputs/`, `reports/` in CI profiles.  
- Label outcomes: implemented / simulated / planned / design-only / blocked.  
- Minimal diff; match existing code style; no dependency bumps unless milestone authorises.

## Upgrade process

- Work **one UPGRADE-M##** at a time per coordinator authorisation.  
- Add `docs/enterprise-upgrade/upgrade-mNN-evidence.md` when implementing.  
- Governance: [docs/enterprise-upgrade/implementation-governance.md](docs/enterprise-upgrade/implementation-governance.md)  
- Traceability: [docs/enterprise-upgrade/requirements-traceability-matrix.md](docs/enterprise-upgrade/requirements-traceability-matrix.md)

## Validation commands

```bash
make verify-environment
make structure-check
make quality          # implementation milestones
make validate-all     # when touching pipelines; skip for doc-only if structure passes
uv lock --check
git diff --check
```

## Evidence preservation

- Do not edit historical milestone evidence files unless the milestone explicitly versions synthetic data.  
- After CI smoke: `git diff -- reports/ data/ outputs/` must be empty for tracked paths.

## Restrictions

- **No commit/push** unless the user explicitly requests.  
- **No live Azure / Foundry / spend** without coordinator approval (UPGRADE-M26+).  
- **No repo rename** until authorised.  
- Do not import Microsoft FrontierWeekHack code without licence review — see [docs/enterprise-upgrade/microsoft-factory-integration-strategy.md](docs/enterprise-upgrade/microsoft-factory-integration-strategy.md).

## Context-reset policy

Update `current-state.md` before stopping. Safe resets after charter/roadmap (M02), vertical slice (M11), pre-cloud (M26).

## Milestone-specific reading

| Milestone | Also read |
| --- | --- |
| M03 contracts | `docs/engineering/data-contracts.md` |
| M04+ synthetic data | Coordinator data-version policy; `configs/synthetic_data*.yaml` |
| M11 vertical slice | Charter Release 1; capability-architecture E2E flow |
| Agent work | Factory strategy; `docs/genai/limitations.md` |
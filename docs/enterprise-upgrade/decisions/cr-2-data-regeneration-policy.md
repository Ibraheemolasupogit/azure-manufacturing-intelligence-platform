# CR-2 — Data regeneration policy (approved)

| Field | Value |
| --- | --- |
| Decision ID | CR-2 |
| Status | **Approved** (repository owner, UPGRADE-M04 authorisation) |
| Date | 2026-12-04 |
| Scope | Synthetic portfolio data under `data/raw/` and milestone evidence |

## Decision

Approved policy for evolving synthetic industrial data without breaking historical Milestones 1–12 evidence.

## Binding rules

1. **Preserve** all committed historical datasets in `data/raw/`, `data/interim/`, `outputs/`, and `reports/` unless a future milestone receives **explicit additional approval** to version those paths.
2. **Generate** new fault, failure, reliability, and label scenarios only under `.generated/` (for example `.generated/fault/raw/`, `.generated/ci/fault/raw/`).
3. Use **isolated, versioned generation profiles** (`configs/synthetic_fault_*.yaml`) with deterministic seeds, manifests, checksums, and lineage files.
4. **Require explicit coordinator approval** before adding or modifying committed `data/raw/` files for fault injection or reliability entities.
5. **Preserve historical reproducibility** — existing `generation_manifest.json` in `data/raw/` remains authoritative for the tracked portfolio sample.
6. **Prevent CI and tests** from modifying tracked portfolio evidence; generation tests must use temporary directories or `.generated/ci/`.
7. **No cloud expenditure** is authorised by this decision.

## Explicit non-authorisation

CR-2 approval does **not** authorise overwriting, regenerating, or amending historical `data/raw/` datasets for UPGRADE-M04.

## Implementation reference

- Fault generation CLI: `scripts/generate_fault_scenarios.py`
- Output guard: `assert_output_path_allowed` in `data_generation.fault_simulation.config`
- Makefile: `generate-fault-ci`, `generate-fault-local`

## Related governance

- [implementation-governance.md](../implementation-governance.md) Gate 0
- [AGENTS.md](../../../AGENTS.md) evidence preservation
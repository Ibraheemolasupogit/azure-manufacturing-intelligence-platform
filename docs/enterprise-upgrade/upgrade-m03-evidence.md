# UPGRADE-M03 — Industrial domain contracts

## Scope

Implementation milestone: typed industrial domain contracts, focused tests, documentation. No raw data regeneration, no fault injection, no M04 work.

## Baseline

| Field | Value |
| --- | --- |
| Accepted baseline | `34773340d045d125702ae467be3d2e6660d552cc` |
| Hosted CI reference (pre-change) | run `47431525387` — SUCCESS |
| M02 / M02A | Formally accepted per coordinator authorisation |

## Gaps addressed

| Gap (pre-M03) | Resolution |
| --- | --- |
| Schemas describe flat files only | `domain.entities` + `domain.hierarchy` |
| Units duplicated in maintenance and ingestion | `domain.measurements` single source |
| No formal fault/failure/maintenance types | `domain.logical_contracts` (M04-ready, no raw files) |
| TireForge vs portfolio IDs | `domain.factory_reference` mapping table |
| Incomplete data-contracts narrative | Updated engineering + domain docs |

## Contracts implemented / extended

- Asset hierarchy from `EntityCatalog`
- `TelemetryReading`, `ProductionEvent`, `QualityObservation`
- Identifier patterns and hierarchy coherence checks
- Registry bindings to `SCHEMAS`
- JSON manifest under `data/contracts/`

## Compatibility

- `data/raw/` schema version **1.0.0** unchanged
- Ingestion rule codes unchanged; equipment unit check delegates to domain measurements
- Tracked raw files validated via new domain tests

## Microsoft Factory alignment

Mapping-only TireForge machine IDs (`MX-001` …) to portfolio `MACH-*`; extended sensor unit catalogue for future scenarios without altering committed telemetry.

## Requirements traceability

| Brief ID | Evidence |
| --- | --- |
| **M02** Domain contracts | `domain/*`, `test_industrial_domain_contracts.py`, `data-contracts.md` |
| RTM UPGRADE-M03 | This file |

## Validation (local)

| Command | Result |
| --- | --- |
| `uv lock --check` | **Pass** |
| `make verify-environment` | **Pass** (after `make install` on macOS hidden-flag quirk) |
| `make structure-check` | **Pass** |
| `make quality` (lint, format, mypy, pytest) | **Pass** — 187 tests |
| `make validate-all` | **Pass** (ingestion through release existing-run) |
| `git diff --check` | **Pass** |
| `git diff reports/ data/raw outputs/` (tracked) | **Empty** after restoring stray `reports/data_quality_report.md` touch |

### Coverage (pytest)

- Total suite: **82%** line coverage (`9293` stmts)
- New package highlights: `domain/entities.py` **81%**, `domain/validation.py` **88%**, `domain/identifiers.py` **93%**

## Trade-offs

[td-m03-industrial-domain-contracts.md](../trade-offs/td-m03-industrial-domain-contracts.md)

## GO / NO-GO

| Scope | Verdict |
| --- | --- |
| M03 implementation complete | **GO** pending coordinator review |
| UPGRADE-M04 | **NO-GO** until CR-2 data policy decided |
| Commit / push | **NO-GO** (not performed) |

## Git status

See coordinator final report (uncommitted changes only).

---

## UPGRADE-M03A — Final acceptance assurance

**Scope:** Post-acceptance checks only (coordinator M03 accepted in principle). No code changes unless defects found.

**Date:** 2025-12-04 (local pass).

### Acceptance checks

| # | Check | Result |
| --- | --- | --- |
| 1 | CI-equivalent smoke (`ingest-ci` → validate through `release-ci` → validate) | **Pass** (`CI_SMOKE_OK`) |
| 2 | Tracked `data/raw/`, `reports/`, `outputs/` unchanged after smoke | **Pass** — aggregate git object digests identical pre/post; `git diff` empty on those paths |
| 3 | `industrial_domain_contract.v1.json` vs `domain.registry` / `domain.measurements` / `SCHEMAS` | **Pass** (`MANIFEST_CHECK: PASS`) |
| 4 | Cross-domain ID validation rejects incoherent plant / line / machine | **Pass** (`CROSS_DOMAIN_REJECTION: PASS` — `ProductionEvent`, `TelemetryReading`, catalog hierarchy) |
| 5 | Whitespace / conflict markers (`git diff --check`, scan changed + untracked) | **Pass** — no trailing whitespace on M03 files |
| 6 | No historical raw regeneration | **Pass** — raw digest unchanged; smoke writes only under `.generated/ci/` |

### Defects corrected during M03A

None.

### Historical evidence integrity

- Tracked portfolio evidence paths untouched by CI smoke profile.
- Historical milestone evidence files not edited in M03A.

### M03A verdict

| Scope | Verdict |
| --- | --- |
| UPGRADE-M03A assurance | **GO** |
| UPGRADE-M04 | **NO-GO** (CR-2; coordinator gate) |
| Commit / push | **NO-GO** (not performed) |
# Industrial entity contracts (UPGRADE-M03)

Typed industrial domain layer for the Meridian synthetic portfolio. Raw dataset files under `data/raw/` remain at schema version **1.0.0**; this document describes the **domain contract version 1.0.0** that sits above them.

## Hierarchy

ISA-95-inspired levels used in code:

- Enterprise group → plant (`PLANT-**`) → production line (`LINE-**-**`) → machine (`MACH-**-**-**`) → sensor (`SENS-*`)

`production_events` uses `production_line_id`; telemetry and quality use `line_id`. The crosswalk is recorded in `data/contracts/industrial_domain_contract.v1.json`.

## Core entities (implemented)

| Domain entity | Raw dataset | Module |
| --- | --- | --- |
| `TelemetryReading` | `equipment_health.jsonl` | `domain.entities` |
| `ProductionEvent` | `production_events.jsonl` | `domain.entities` |
| `QualityObservation` | `quality_checks.csv` | `domain.entities` |
| `AssetHierarchy` | synthetic catalog | `domain.hierarchy` |

Supply-chain datasets remain governed by `data_generation.schemas` and ingestion validators; domain bindings are listed in `domain.registry` without additional row parsers in M03.

## Logical entities (M04 targets)

Defined in `domain.logical_contracts` only — **no tracked raw files yet**:

- `OperatingState`, `FaultObservation`, `FailureEvent`, `MaintenanceEvent`

Fault injection and reliability tables are explicitly deferred to **UPGRADE-M04**.

## Units and time

- Portfolio sensor units: `vibration` → `mm_s`, `temperature` → `celsius`
- Factory reference profile (mapping only): adds `pressure` → `kpa`, `rpm` → `rpm` for TireForge alignment without changing portfolio raw data
- Timestamps: UTC ISO-8601 with `Z` suffix in committed samples

## Microsoft Factory alignment

Optional TireForge machine ID mapping lives in `domain.factory_reference` (`MX-001` → `MACH-01-01-01`, etc.). Portfolio `MACH-*` identifiers remain canonical for ingestion and historical evidence.

## Validation entry points

- `domain.validation.validate_raw_dataset_file` — row-level domain checks for industrial core datasets
- `domain.validation.validate_default_smoke_catalog` — catalog hierarchy integrity
- Ingestion continues to use `validation.record_rules` and `validation.domain_rules` (unchanged behaviour; shared unit lookup via `domain.measurements`)
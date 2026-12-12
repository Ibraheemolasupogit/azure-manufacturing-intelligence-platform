# TD-M07 — OEE measurement and aggregation

## Context

Tracked `ProductionEvent` records provide quantities, cycle times, and per-event downtime minutes but not a complete planned production schedule. M06 gold `production_summary.json` is aggregate-only and insufficient for machine-level, time-window OEE.

## Decision

1. **Fail-closed OEE:** Without governed time evidence, emit `oee = null` and quantity-only metrics where still meaningful.
2. **Supplemental synthetic time evidence** under `.generated/` only (CR-2); never mutate tracked `data/raw/`, `data/interim/`, `reports/`, or `outputs/`.
3. **Aggregation:** Line/plant views use ratio-of-sums; never average machine OEE percentages. At line grain, disagreeing ideal-cycle **provenance** across machines nulls **performance** only (`MIXED_IDEAL_CYCLE_AT_LINE`); availability stays time-based.
4. **Physical fidelity:** Line/plant OEE is an analytical composite over parallel machine intervals — not guaranteed to match one serial production line unless layout aligns.
5. **Quality proxy:** `accepted_quantity / produced_quantity` is labelled explicitly; not first-pass yield.

## Consequences

- Portfolio CI runs include many `null` OEE rows where time evidence is synthetic-assumed but performance exceeds physical bounds or quantities disagree.
- Plant OEE is a **portfolio composite**, not a single physical line runtime.

## Alternatives rejected

- Inferring uptime from `operating_status` or telemetry density (rejected — weak evidence).
- Writing KPI results into historical dashboard CSVs (rejected — violates milestone immutability).
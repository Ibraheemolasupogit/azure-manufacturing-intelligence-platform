# Manufacturing KPI and OEE engine

Governed analytical module (`manufacturing_intelligence.manufacturing_kpi`) for UPGRADE-M07.

## Formulas (definition version `1.0.0`)

| Metric | Definition | Units |
| --- | --- | --- |
| **Availability** | Run time ÷ Planned production time | seconds / seconds |
| **Performance** | Ideal cycle time × Total units ÷ Run time | (seconds×count) / seconds |
| **Quality** | Accepted units ÷ Produced units | count / count |
| **OEE** | Availability × Performance × Quality | dimensionless product |

**Planned production time** = \((\text{planned\_end} - \text{planned\_start}) - \text{planned\_exclusions}\) on half-open UTC windows \([start, end)\).

**Run time** = Planned production time − merged downtime seconds (non-overlapping downtime intervals clipped to the planned window).

## Evidence classes

| Class | Use |
| --- | --- |
| `observed_portfolio` | Quantities from `data/interim/accepted/production_events.jsonl` |
| `synthetic_assumed` | Supplemental `production_time_evidence.jsonl` generated under `.generated/` (CR-2) |
| `unavailable` | OEE components set to `null` with explicit `reason_codes` |

Operating status and telemetry presence are **not** used as uptime proxies.

## Aggregation

- **Machine:** interval-level components with linked production events.
- **Line / plant:** **ratio of sums** on availability, performance, and quality numerators/denominators.
- **Mixed ideal-cycle provenance at line:** when machines on one line disagree on `ideal_cycle_time` provenance, **line performance** (and line OEE) is set to `null` with `MIXED_IDEAL_CYCLE_AT_LINE`; **availability** remains a ratio-of-sums (ideal cycle time does not govern uptime).
- **Forbidden:** unweighted mean of machine OEE percentages.

Line and plant rollups are **analytical portfolio composites** (summed machine time and quantity numerators). They are not a single serial bottleneck runtime unless the physical layout matches that model (see TD-M07).

## CI profile provenance (`manufacturing_kpi_ci.yaml`)

| Input | Source |
| --- | --- |
| Production quantities | Tracked **historical** `data/interim/accepted/production_events.jsonl` (not `.generated/ci/interim` from `ingest-ci`) |
| Time evidence | **Synthetic assumed**, generated under `.generated/ci/manufacturing_kpi/` when `generate_synthetic_time_evidence: true` |

Record counts at the configured window (`2026-01-portfolio-shift-1`): **168** machine-interval rows (**6** machines — one per production line in the accepted portfolio — × **28** production-order intervals each), **6** line rollups, **3** plant rollups (**56** machine-interval rows per plant).

When `evidence_class` is `synthetic_assumed`, OEE components are **computed** from governed formulas and supplemental schedules — not independently **field-measured** OEE. JSON `oee_status: measured` means all three components were computable, not shop-floor instrumentation.

## CLI

```bash
make manufacturing-kpi-ci
make validate-manufacturing-kpi-ci
```

Outputs under `.generated/ci/manufacturing_kpi/` (manifest, JSONL KPI records, validation report, dashboard CSV).

## Deferred metrics (master brief)

MTBF, MTTR, takt time, energy intensity, inventory turnover, and cost of poor quality remain **unavailable** without additional contracts.
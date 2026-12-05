# TD-M04 — Synthetic fault injection under CR-2

## Context

Brief §16 requires configurable fault injection and reliability entities. Historical Milestone 2 already generates flat `equipment_health` without explicit faults. UPGRADE-M03 defined logical contracts without raw files.

## Decision

Extend `data_generation` with an isolated `fault_simulation` package writing only to `.generated/`, rather than mutating tracked `data/raw/`.

## Alternatives considered

| Option | Outcome |
| --- | --- |
| Regenerate `data/raw/` with faults | Rejected — breaks historical checksums without CR-2 |
| Separate demo repo | Rejected — breaks vertical-slice cohesion |
| Inline fault logic into `generator.py` | Rejected — would tempt default writes to `data/raw/` |

## Consequences

- Positive: CR-2 compliant; deterministic manifests; ingestion unchanged.
- Negative: Dual telemetry paths (tracked sample vs instrumented scenarios) until an approved raw version bump.
- Follow-up: M05 leakage-safe features; optional ingestion profile for `.generated/fault/raw`.
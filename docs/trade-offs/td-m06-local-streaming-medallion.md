# TD-M06 — Local streaming simulator vs cloud stream platform

| Field | Value |
| --- | --- |
| Decision | Bounded in-process simulator with medallion folders under `.generated/` |
| Status | Implemented (local) |
| UPGRADE | M06 |

## Context

Brief M05–M06 require replay, deduplication, late events, and bronze/silver/gold products without obligating Kafka, Event Hubs, or cloud spend for acceptance.

## Decision

1. **Simulator** replays governed batch sources (M04 telemetry, portfolio production/quality) with deterministic fault injection.
2. **Bronze** stores every delivery attempt; silver applies governance; gold exposes observable products only.
3. **Checkpoints** are local JSON with atomic replace — not durable distributed offsets.

## Consequences

- Acceptance tests run in CI without containers or cloud resources.
- Delivery semantics are documented as **at-least-once to bronze** with idempotent silver/gold — not exactly-once end-to-end.
- Future Azure mapping is documented in the event contract JSON; migration would swap the simulator ingress for Event Hubs consumers while retaining envelope and manifest conventions.

## M06A recovery notes (measured)

- Checkpoints advance only after bronze batch `fsync`; alignment validated via bronze record count + SHA-256.
- **Overwrite** runs must not reuse a pre-delete checkpoint (fixed in `pipeline.py` during M06A).
- Peak RSS for CI profile ≈ **67 MiB** in-process Python (not sub-megabyte shell wrapper measurements).

## Alternatives considered

| Option | Why not now |
| --- | --- |
| Embedded Kafka / Redpanda in CI | Heavier agents, slower CI, operational burden |
| Live Event Hubs | Violates local-first and no-spend gates |
| Batch-only rename of ingestion outputs | Does not satisfy replay, duplicate, or checkpoint requirements |
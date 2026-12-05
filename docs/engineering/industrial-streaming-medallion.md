# Industrial streaming and medallion data products (UPGRADE-M06)

Local-first governed streaming replay, bronze/silver/gold products, and observability aligned with Brief M05–M06.

## Module

`src/manufacturing_intelligence/industrial_streaming/`

| Component | Role |
| --- | --- |
| `contract.py` | Versioned event envelope, payload checksums, ground-truth exclusion |
| `sources.py` | M04 telemetry + portfolio production/quality materialisation |
| `simulator.py` | Deterministic replay, duplicates, reorder, late and invalid deliveries |
| `bronze.py` | Append-only raw persistence (no silent drops) |
| `silver.py` | Schema/domain validation, dedup, conflict quarantine |
| `gold.py` | Observable telemetry and summaries (M05-compatible telemetry JSONL) |
| `checkpoint.py` | Durable local checkpoint with atomic replace |
| `pipeline.py` | Orchestration and manifests under `.generated/` |

## Event contract

Machine-readable: `data/contracts/industrial_streaming_event_contract.v1.json` (`1.0.0`).

Ground-truth and reliability label streams are **excluded** from operational types.

## Execution profiles

```bash
make generate-fault-ci          # prerequisite for CI telemetry source
make industrial-streaming-ci    # bounded CI profile → .generated/ci/streaming
make validate-industrial-streaming-ci

make generate-fault-local       # optional for local demo
make industrial-streaming-local # → .generated/streaming
```

Fault-injection profile: `configs/industrial_streaming_fault_injection.yaml` (interrupt after two micro-batches).

## Delivery guarantees (actual)

| Layer | Guarantee |
| --- | --- |
| Simulator | **At-least-once** delivery to bronze (including duplicates and invalid payloads) |
| Bronze | Append-only; duplicates and invalid events retained |
| Silver | Deterministic deduplication for identical `event_id` + payload checksum; conflicting IDs quarantined |
| Gold | Deterministic curation from silver accepted set |
| Checkpoint | Atomic file replace; supports resume after simulated interrupt |

**Not claimed:** distributed exactly-once, Kafka/Event Hubs, or cloud stream processing.

## Azure mapping (design-only)

Event Hubs ingress → bronze lake paths → stream validation (ASA/Spark) → Fabric gold tables with Purview lineage. No live deployment in M06.

## M05 integration

Gold `observable_telemetry.jsonl` preserves M04/M05 telemetry grain (`timestamp`, `measurement`, `sensor_event_id`, …) and is consumable by `normalize_telemetry_frame` / `features.io.telemetry_dataframe`.
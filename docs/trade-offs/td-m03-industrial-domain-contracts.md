# TD-M03 — Industrial domain contract layer

## Context

Brief **M02** requires typed industrial entities before synthetic fault injection (Brief **M03** / UPGRADE-M04). Historical Milestones 2–3 already ship flat raw files and ingestion validators.

## Decision

Introduce `manufacturing_intelligence.domain` as a **read-only contract layer** over existing `schemas.py` and `catalog.py`, without changing raw column sets or regenerating `data/raw/`.

## Alternatives considered

| Option | Outcome |
| --- | --- |
| Bump raw schema to 1.1.0 with new columns | Rejected — violates CR-2 pending policy and risks historical evidence drift |
| Replace `MACH-*` with TireForge `MX-*` IDs | Rejected — migration deferred to UPGRADE-M20 mapping milestone |
| Single mega-schema Pydantic model per dataset | Rejected — duplicates ingestion pipeline; domain entities used for tests and future APIs only |

## Consequences

- Positive: Clear entity mapping for DS/MLE/M04; shared unit conventions; factory mapping isolated
- Negative: Two validation layers (ingestion + domain) must stay aligned on units and invariants
- Follow-up: M04 adds logical entities to synthetic generators under coordinator data-version sign-off
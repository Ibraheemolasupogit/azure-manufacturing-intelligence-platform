# TD-M13 — Local JSON registry vs MLflow / Azure ML

## Context

UPGRADE-M13 must demonstrate governed promotion, inference contracts, monitoring, and retraining **without** cloud spend or a heavyweight tracking platform.

## Options

| Option | Pros | Cons |
| --- | --- | --- |
| **Local JSON registry (chosen)** | Deterministic CI; manifest checksums; no secrets; aligns with local-first charter | No multi-user RBAC, experiment UI, or managed endpoints |
| MLflow open-source | Rich experiment tracking | Extra service/process; dependency surface |
| Azure ML registry | Production path | Blocked without coordinator auth (M26+) |

## Decision

Implement `model_registry.json` under run outputs with immutable version records, promotion audit files, and JSON model artefacts.

Map concepts to Azure ML in architecture docs; defer live integration to post–Gate C′ milestones.

## Consequences

- Demonstration approval is explicit and separate from production deployment.
- Cross-model acceptance for Gate C′ still depends on UPGRADE-M16/M17 evidence.
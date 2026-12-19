# Industrial MLOps engineering runbook (UPGRADE-M13)

**Capability label:** implemented (local foundation) — not Azure ML, MLflow, or production serving.

## Scope

Bounded local lifecycle:

`training → evaluation → registry → promotion → inference → monitoring → retrain candidate → promote/reject → rollback`

Package: `manufacturing_intelligence.industrial_mlops`.

## Commands

| Profile | Command |
| --- | --- |
| CI (deterministic fixtures) | `make industrial-mlops-ci` |
| Validator | `make validate-industrial-mlops-ci` |
| Local + M10A evidence | `make industrial-mlops-m10a-local` |
| Local fixtures only | `make industrial-mlops-local` |

Outputs under `.generated/` only.

## Registry lifecycle

```mermaid
stateDiagram-v2
    [*] --> candidate: register_candidate
    candidate --> approved_demonstration: promotion criteria met
    candidate --> rejected: criteria failed
    approved_demonstration --> archived: superseded or rollback target swap
    archived --> approved_demonstration: rollback_to_version
    rejected --> [*]
```

- **approved_demonstration** is not production deployment approval.
- Production promotion requests are rejected (`production_deployment_not_authorised_m13`).

## Promotion policy (prespecified)

Policy version `2026.12-m13-prespecified` (see `configs/industrial_mlops_*.yaml`):

| Criterion | Threshold |
| --- | ---: |
| PR-AUC (mature eval) | ≥ 0.03 |
| Recall @ decision threshold | ≥ 0.05 |
| Alert rate when eval positives exist | ≥ 0.01 |
| ECE | ≤ 0.25 |
| Mature evaluation rows | required |
| Artefact integrity | required |

M10A calibrated logistic models **fail** these criteria (zero alerts at 0.5); local demo records **rejection**.

## Inference API (local FastAPI)

Factory: `create_inference_app(InferenceRuntime(registry_root=...))`.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Liveness |
| `GET /ready` | Approved model + integrity |
| `GET /v1/models/current` | Metadata |
| `POST /v1/predictions/failure-risk` | Versioned prediction contract |

Fail-closed when no approved model, integrity failure, schema mismatch, or missing features.

Models load as **JSON linear artefacts only** (`linear_scoring_json_v1`) — no pickle.

## Monitoring

| Signal | Method |
| --- | --- |
| Schema violations | Per-request feature validation |
| Missingness | Slot-level missing rate |
| Feature / prediction drift | PSI (≥30 samples, 10 bins, alert ≥0.25) |
| Mature-label performance | Recall @0.5 when labels present |
| Freshness | Configured hours metadata |

Drift alerts do **not** imply confirmed degradation without mature labels.

## Retraining demonstration

1. Monitoring trigger (drift alert or recall guardrail).
2. Eligibility assessment (versioned fixture rows).
3. **Actual fit:** `train_fixture_linear_model` on chronological **train** fold only; export JSON artefact.
4. Compare champion vs challenger on **holdout** tail (default 25%); audit records input SHA-256 and artefact SHA-256.
5. Challenger promotion uses holdout evaluation metrics only — **no** fabricated scores.
6. **No** automatic production promotion.

## Champion transition and rollback

After retraining, a **successor** fixture (`fixture-champion-v2`) is promoted to supersede v1, then **rollback** restores v1. Audit: `governance/champion_transition_audit.json`. This is separate from drift challenger rejection.

## Model lifecycle limitations

- No cloud registry, A/B endpoints, or edge deployment.
- M10 sklearn bundles are not exported; M10 registration uses evaluation evidence + stub metadata.
- Gate C′ remains open until UPGRADE-M16/M17 quality/CV workloads land.

## Trade-offs

See [td-m13-local-registry-vs-managed-mlops.md](../trade-offs/td-m13-local-registry-vs-managed-mlops.md).
# TD-M10 — Failure prediction validity and evaluation limits

## Decision

Prospective horizon labels are built in M10 (not M04). M04 point flags remain retrospective; they are **not** used as model features.

## Trade-offs

| Topic | Choice | Limitation |
| --- | --- | --- |
| CI smoke (2 assets) | Contract + pipeline only | Held-out metrics suppressed (`no_matured_evaluation_rows`) |
| M09 12-machine cohort | Pipeline + reliability integration | Chronological eval suppressed: failures precede eval window |
| M10A 80-machine / 14-day cohort | Single prespecified assurance pass | Chronological metrics available; extreme imbalance persists |
| Row vs asset evidence | Rows scored; metrics report asset counts | Repeated readings inflate row support |
| Chronological + asset holdout | Both configured on eval profile | Conflict reported when partitions cannot overlap cleanly |
| Calibration | Sigmoid on calibration slice | Suppressed when class support insufficient |
| Heuristic baseline | Point-in-time allowlisted features | Not identical to M07 maintenance portfolio heuristic |
| Exposure | Runtime/service hours excluded | No silent repair of M04 exposure totals |

## Non-goals

Held-out claims on CI smoke, cloud deployment, M11 vertical slice integration, and historical `data/raw` regeneration (CR-2).
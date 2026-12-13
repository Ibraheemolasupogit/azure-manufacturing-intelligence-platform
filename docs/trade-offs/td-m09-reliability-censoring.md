# TD-M09 — Reliability censoring and synthetic cohort limitations

## Decision

Treat M04 `reliability_observations.jsonl` rows as **non-renewal first-failure episodes** per machine with administrative right censoring at `observation_end`. Do not split episodes on preventive maintenance unless a future contract defines renewal.

## Rationale

- Matches simulator semantics (`failed_during_window` XOR `right_censored`).
- Avoids inventing operational exposure when only calendar windows exist.
- Keeps CI smoke (2 assets) contract-only; defers confident parametric fits to the bounded 12-machine eval profile.

## Trade-offs

| Topic | Choice | Limitation |
| --- | --- | --- |
| Censoring | Administrative window end | Not independent censoring; scenario-driven |
| Weibull | MLE with suppression rules | Small samples yield wide uncertainty or suppression |
| RUL | Model-conditional only | No oracle TTF from labels in operational outputs |
| MTBF / MTTR | Mostly suppressed | Non-recurrent single-episode cohort; MTTR corrective-only when reported |
| Operational exposure | Audited, not rewritten | TD-M04-EXPOSURE; operational incidence suppressed when unjustified |
| Late entry | Rejected | Not represented in M04 observations |

## Non-goals

Production reliability claims, causal maintenance effects, and cloud deployment (deferred to later upgrades).
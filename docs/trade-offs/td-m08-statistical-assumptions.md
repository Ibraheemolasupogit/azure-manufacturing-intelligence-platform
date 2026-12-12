# TD-M08 — Statistical assumptions and industrial inference

## Decision

Industrial EDA keeps **descriptive** and **inferential** layers separate, surfaces sample sizes and failed assumptions explicitly, and refuses to treat high-frequency telemetry rows or repeated production events as independent observations.

## Assumption handling

| Method | Assumptions checked | Fallback |
| --- | --- | --- |
| Mean confidence interval | Independent analysis units; approximate normality or moderate n | Suppressed when observations exceed independent units, or when units < 3 |
| Student / Welch t-test | Normality (Shapiro on each group when 3≤n≤5000); Levene for equal variance; ≥3 independent units per group | Mann–Whitney U when normality not supported |
| Pearson / Spearman | Finite variance; paired finite values; stratified by comparable measurement | Report limitation when constant or n<3 |
| IQR outliers | At least four values | Report unavailable |

## Pseudo-replication

- Repeated sensor readings are summarised to machine or machine-day aggregates for **descriptive** reporting only when asset counts are insufficient.
- Row-level and machine-day inferential p-values and CIs are **suppressed** with explicit reason codes when independent asset counts are below thresholds or when multiple observations map to the same asset.
- Effect sizes may be retained as **descriptive** (`cohens_d_descriptive`) without accompanying inferential tests.

Minimum independent units for inferential claims: **3** (aligned with `MIN_INFERENTIAL_SAMPLE`).

## Multiple testing

Exploratory plant-level cycle-time contrasts use Benjamini–Hochberg FDR only when at least one pairwise plant comparison produces a valid inferential p-value at machine-level units. Otherwise adjustment is suppressed.

## Measurement comparability (Study B)

`measured_value` across distinct `quality_metric` values (different characteristics and specifications) must not be pooled for inferential CIs or cross-domain correlations. Summaries are stratified per metric with **machine_id** as the independent unit for inspections. Metadata field `batch_id_uniqueness_implies_independence` is always **false**: distinct `batch_id` per observation row is not treated as statistical independence. Study D batch joins follow the same stratification policy as Study B.

## SPC integration

M08 does not implement an SPC engine. CI runs **quality analytics before industrial EDA** so Study B can reference validated `process_capability.csv` and manifest checksums from `.generated/ci/quality/`.

## Evidence classes

- Historical portfolio (`production_events`, `quality_checks`) — checksum-stable interim paths.
- Supplemental synthetic fault telemetry (M04, `.generated/` only).
- Retrospective ground-truth labels — diagnosis evaluation only, not operational labels.
- Derived statistics — reproducible from manifest inputs and framework version `1.0.0`.
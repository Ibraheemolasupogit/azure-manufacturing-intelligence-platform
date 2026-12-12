# Industrial EDA framework

Governed applied statistics module (`manufacturing_intelligence.industrial_eda`) for UPGRADE-M08.

## Capabilities

| Layer | Scope |
| --- | --- |
| Descriptive | Profiling, missingness, duplicates, distribution summaries, IQR outliers, grouped plant/line/machine/shift views |
| Inferential | t and Mann–Whitney comparisons, Cohen's d, Student-t mean CIs, Shapiro/Levene diagnostics, Benjamini–Hochberg and Bonferroni adjustment |
| Correlation | Pearson and Spearman with pairwise sample sizes and zero-variance guards |
| Statistical units | `sampling_units` enforces independent-asset counts; suppresses row-level p-values/CIs with explicit reason codes |
| Clustering safeguards | Telemetry collapsed to machine-day or machine means for descriptive views; repeated-reading diagnostics |
| Join governance | Cardinality and temporal alignment checks for cross-domain studies |

## Studies

1. **Production performance** — throughput proxy, cycle-time and downtime variation, plant/line/machine summaries, optional M07 KPI provenance.
2. **Manufacturing quality** — defect/rejection patterns, process variability; inferential `measured_value` summaries stratified by `quality_metric`; references governed `process_capability.csv` when quality analytics outputs are supplied.
3. **Equipment telemetry** — temperature/vibration distributions on M04 synthetic telemetry; healthy vs anomalous **descriptive** effect sizes with machine-level inferential suppression when independent assets are insufficient.
4. **Cross-domain** — batch and machine joins across production, quality, and aggregated telemetry; invalid cardinality flagged.

All studies declare synthetic-only and observational limitations. No causal or production-validity claims.

## Dependencies

- `scipy` — parametric/nonparametric tests and assumption diagnostics.
- `matplotlib` — optional reproducible histogram artefact for production cycle times.

## Commands

```bash
make industrial-eda-ci
make validate-industrial-eda-ci
make industrial-eda-local
```

CI profile: `configs/industrial_eda_ci.yaml` → `.generated/ci/industrial_eda/` (manifest, JSON studies, CSV highlights, markdown report, plot when enabled).

Run order in hosted CI: after `make manufacturing-kpi-ci`, **`make quality-analytics-ci`**, and M04 fault generation (telemetry paths). Study B references `.generated/ci/quality/` capability artefacts; EDA does not run SPC itself.
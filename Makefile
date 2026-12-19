UV ?= uv
VENV ?= .venv
PYTHON ?= $(VENV)/bin/python

.PHONY: install sync verify-environment format lint type-check test structure-check generate-data generate-data-ci validate-generation generate-fault-ci generate-fault-local validate-fault-generation generate-fault-anomaly-eval generate-fault-anomaly-eval-m05a generate-fault-reliability-eval anomaly-evaluation-ci validate-anomaly-evaluation-ci anomaly-evaluation-m05a industrial-streaming-ci industrial-streaming-local validate-industrial-streaming-ci manufacturing-kpi-ci manufacturing-kpi-local validate-manufacturing-kpi-ci industrial-eda-ci industrial-eda-local validate-industrial-eda-ci industrial-eda-ci-smoke industrial-reliability-ci industrial-reliability-local industrial-reliability-eval-local validate-industrial-reliability-ci industrial-experimentation-ci industrial-experimentation-local industrial-experimentation-eval-local validate-industrial-experimentation-ci industrial-mlops-ci industrial-mlops-local industrial-mlops-m10a-local validate-industrial-mlops-ci failure-risk-ci failure-risk-local failure-risk-eval-local validate-failure-risk-ci industrial-vertical-slice-ci validate-industrial-vertical-slice-ci prepare-release1-production-events manufacturing-kpi-release1-local anomaly-evaluation-release1-local industrial-vertical-slice-release1-local ingest ingest-ci validate-ingestion prepare-forecast-data forecast forecast-ci validate-forecast inventory inventory-ci validate-inventory quality-analytics quality-analytics-ci validate-quality-analytics maintenance maintenance-ci validate-maintenance monitoring monitoring-ci validate-monitoring genai genai-ci validate-genai dashboard dashboard-ci validate-dashboard architecture architecture-ci validate-architecture release release-ci validate-release validate-all quality clean clean-ci-generated

install: sync

sync:
	$(UV) sync --frozen --extra dev
	@if [ "$$(uname -s)" = "Darwin" ]; then chflags -R nohidden $(VENV) 2>/dev/null || true; fi

verify-environment:
	$(PYTHON) scripts/verify_environment.py

format:
	$(PYTHON) -m ruff format .

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .

type-check:
	$(PYTHON) -m mypy

test:
	$(PYTHON) -m pytest

structure-check:
	$(PYTHON) scripts/check_structure.py

generate-data:
	$(PYTHON) scripts/generate_synthetic_data.py --config configs/synthetic_data.yaml --overwrite

generate-data-ci:
	$(PYTHON) scripts/generate_synthetic_data.py --config configs/synthetic_data_ci.yaml --output-dir .generated/ci/raw --overwrite

validate-generation:
	$(PYTHON) scripts/generate_synthetic_data.py --validate-existing --output-dir data/raw

generate-fault-ci:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_ci.yaml --output-dir .generated/ci/fault/raw --overwrite

generate-fault-local:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_local.yaml --output-dir .generated/fault/raw --overwrite

validate-fault-generation:
	$(PYTHON) scripts/generate_fault_scenarios.py --validate-existing --output-dir .generated/fault/raw

generate-fault-anomaly-eval:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_anomaly_eval.yaml --output-dir .generated/fault/anomaly_eval/raw --overwrite

generate-fault-anomaly-eval-m05a:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_anomaly_eval_m05a.yaml --output-dir .generated/fault/anomaly_eval_m05a/raw --overwrite

generate-fault-reliability-eval:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_reliability_eval.yaml --output-dir .generated/reliability_eval/fault/raw --overwrite

generate-fault-failure-risk-m10a:
	$(PYTHON) scripts/generate_fault_scenarios.py --config configs/synthetic_fault_failure_risk_m10a.yaml --output-dir .generated/failure_risk_m10a/fault/raw --overwrite

anomaly-evaluation-m05a:
	$(PYTHON) -m manufacturing_intelligence.industrial_anomaly --config configs/anomaly_evaluation_m05a.yaml --overwrite

anomaly-evaluation-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_anomaly --config configs/anomaly_evaluation_ci.yaml --overwrite

validate-anomaly-evaluation-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_anomaly --config configs/anomaly_evaluation_ci.yaml --validate-existing-run --output-directory .generated/ci/anomaly

industrial-streaming-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_streaming --config configs/industrial_streaming_ci.yaml --overwrite

industrial-streaming-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_streaming --config configs/industrial_streaming_local.yaml --overwrite

industrial-streaming-m06a-assurance:
	$(PYTHON) -m manufacturing_intelligence.industrial_streaming --config configs/industrial_streaming_m06a_assurance.yaml --overwrite

validate-industrial-streaming-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_streaming --config configs/industrial_streaming_ci.yaml --validate-existing-run --output-directory .generated/ci/streaming

manufacturing-kpi-ci:
	$(PYTHON) -m manufacturing_intelligence.manufacturing_kpi --config configs/manufacturing_kpi_ci.yaml --overwrite

manufacturing-kpi-local:
	$(PYTHON) -m manufacturing_intelligence.manufacturing_kpi --config configs/manufacturing_kpi_local.yaml --overwrite

validate-manufacturing-kpi-ci:
	$(PYTHON) -m manufacturing_intelligence.manufacturing_kpi --config configs/manufacturing_kpi_ci.yaml --validate-existing-run --output-directory .generated/ci/manufacturing_kpi

industrial-eda-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_eda --config configs/industrial_eda_ci.yaml --overwrite

industrial-eda-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_eda --config configs/industrial_eda_local.yaml --overwrite

validate-industrial-eda-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_eda --config configs/industrial_eda_ci.yaml --validate-existing-run --output-directory .generated/ci/industrial_eda

industrial-reliability-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_reliability --config configs/industrial_reliability_ci.yaml --overwrite

industrial-reliability-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_reliability --config configs/industrial_reliability_local.yaml --overwrite

industrial-reliability-eval-local: generate-fault-reliability-eval industrial-reliability-local

validate-industrial-reliability-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_reliability --config configs/industrial_reliability_ci.yaml --validate-existing-run --output-directory .generated/ci/industrial_reliability

industrial-experimentation-ci: generate-fault-ci
	$(PYTHON) -m manufacturing_intelligence.industrial_experimentation --config configs/industrial_experimentation_ci.yaml --overwrite

industrial-experimentation-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_experimentation --config configs/industrial_experimentation_local.yaml --overwrite

industrial-experimentation-eval-local: generate-fault-reliability-eval industrial-experimentation-local

validate-industrial-experimentation-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_experimentation --config configs/industrial_experimentation_ci.yaml --validate-existing-run --output-directory .generated/ci/industrial_experimentation

industrial-mlops-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_mlops --config configs/industrial_mlops_ci.yaml --overwrite

industrial-mlops-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_mlops --config configs/industrial_mlops_local.yaml --overwrite

industrial-mlops-m10a-local: failure-risk-m10a-eval industrial-mlops-local

validate-industrial-mlops-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_mlops --config configs/industrial_mlops_ci.yaml --validate-existing-run --output-directory .generated/ci/industrial_mlops

failure-risk-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_failure_risk --config configs/failure_risk_ci.yaml --overwrite

failure-risk-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_failure_risk --config configs/failure_risk_local.yaml --overwrite

failure-risk-eval-local: generate-fault-reliability-eval failure-risk-local

failure-risk-m10a-eval: generate-fault-failure-risk-m10a
	$(PYTHON) -m manufacturing_intelligence.industrial_failure_risk --config configs/failure_risk_m10a_eval.yaml --overwrite

validate-failure-risk-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_failure_risk --config configs/failure_risk_ci.yaml --validate-existing-run --output-directory .generated/ci/failure_risk

industrial-vertical-slice-ci: generate-fault-ci anomaly-evaluation-ci manufacturing-kpi-ci failure-risk-ci
	$(PYTHON) -m manufacturing_intelligence.industrial_vertical_slice --config configs/industrial_vertical_slice_ci.yaml --overwrite

validate-industrial-vertical-slice-ci:
	$(PYTHON) -m manufacturing_intelligence.industrial_vertical_slice --config configs/industrial_vertical_slice_ci.yaml --validate-existing-run --output-directory .generated/ci/industrial_vertical_slice

prepare-release1-production-events:
	$(PYTHON) scripts/prepare_release1_production_events.py --overwrite

manufacturing-kpi-release1-local:
	$(PYTHON) -m manufacturing_intelligence.manufacturing_kpi --config configs/manufacturing_kpi_release1_local.yaml --overwrite

anomaly-evaluation-release1-local:
	$(PYTHON) -m manufacturing_intelligence.industrial_anomaly --config configs/anomaly_evaluation_release1_local.yaml --overwrite

industrial-vertical-slice-release1-local: failure-risk-m10a-eval prepare-release1-production-events manufacturing-kpi-release1-local anomaly-evaluation-release1-local
	$(PYTHON) -m manufacturing_intelligence.industrial_vertical_slice --config configs/industrial_vertical_slice_release1_local.yaml --run-release1-assurance --overwrite

clean-ci-generated:
	rm -rf .generated/ci

industrial-eda-ci-smoke:
	rm -rf .generated/ci/fault .generated/ci/manufacturing_kpi .generated/ci/quality .generated/ci/industrial_eda .generated/ci/industrial_reliability .generated/ci/failure_risk .generated/ci/interim
	$(MAKE) generate-fault-ci manufacturing-kpi-ci quality-analytics-ci industrial-eda-ci validate-industrial-eda-ci industrial-reliability-ci validate-industrial-reliability-ci failure-risk-ci validate-failure-risk-ci ingest-ci

ingest:
	$(PYTHON) -m manufacturing_intelligence.ingestion --config configs/ingestion.yaml --overwrite

ingest-ci:
	$(PYTHON) -m manufacturing_intelligence.ingestion --config configs/ingestion_ci.yaml --overwrite

validate-ingestion:
	$(PYTHON) -m manufacturing_intelligence.ingestion --config configs/ingestion.yaml --validate-existing-run

prepare-forecast-data:
	$(PYTHON) scripts/prepare_forecasting_data.py --overwrite

forecast:
	$(PYTHON) -m manufacturing_intelligence.forecasting --config configs/forecasting.yaml --overwrite

forecast-ci:
	$(PYTHON) -m manufacturing_intelligence.forecasting --config configs/forecasting_ci.yaml --overwrite

validate-forecast:
	$(PYTHON) -m manufacturing_intelligence.forecasting --config configs/forecasting.yaml --validate-existing-run

inventory:
	$(PYTHON) -m manufacturing_intelligence.inventory --config configs/inventory.yaml --overwrite

inventory-ci:
	$(PYTHON) -m manufacturing_intelligence.inventory --config configs/inventory_ci.yaml --overwrite

validate-inventory:
	$(PYTHON) -m manufacturing_intelligence.inventory --config configs/inventory.yaml --validate-existing-run

quality-analytics:
	$(PYTHON) -m manufacturing_intelligence.quality --config configs/quality.yaml --overwrite

quality-analytics-ci:
	$(PYTHON) -m manufacturing_intelligence.quality --config configs/quality_ci.yaml --overwrite

validate-quality-analytics:
	$(PYTHON) -m manufacturing_intelligence.quality --config configs/quality.yaml --validate-existing-run

maintenance:
	$(PYTHON) -m manufacturing_intelligence.maintenance --config configs/maintenance.yaml --overwrite

maintenance-ci:
	$(PYTHON) -m manufacturing_intelligence.maintenance --config configs/maintenance_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.maintenance --config configs/maintenance_ci.yaml --validate-existing-run --output-directory .generated/ci/maintenance

validate-maintenance:
	$(PYTHON) -m manufacturing_intelligence.maintenance --config configs/maintenance.yaml --validate-existing-run

monitoring:
	$(PYTHON) -m manufacturing_intelligence.monitoring --config configs/monitoring.yaml --overwrite

monitoring-ci:
	$(PYTHON) -m manufacturing_intelligence.monitoring --config configs/monitoring_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.monitoring --config configs/monitoring_ci.yaml --validate-existing-run --output-directory .generated/ci/monitoring

validate-monitoring:
	$(PYTHON) -m manufacturing_intelligence.monitoring --config configs/monitoring.yaml --validate-existing-run

genai:
	$(PYTHON) -m manufacturing_intelligence.genai --config configs/genai.yaml --overwrite

genai-ci:
	$(PYTHON) -m manufacturing_intelligence.genai --config configs/genai_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.genai --config configs/genai_ci.yaml --validate-existing-run --output-directory .generated/ci/genai

validate-genai:
	$(PYTHON) -m manufacturing_intelligence.genai --config configs/genai.yaml --validate-existing-run

dashboard:
	$(PYTHON) -m manufacturing_intelligence.dashboard --config configs/dashboard.yaml --overwrite

dashboard-ci:
	$(PYTHON) -m manufacturing_intelligence.dashboard --config configs/dashboard_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.dashboard --config configs/dashboard_ci.yaml --validate-existing-run --output-directory .generated/ci/dashboard

validate-dashboard:
	$(PYTHON) -m manufacturing_intelligence.dashboard --config configs/dashboard.yaml --validate-existing-run

architecture:
	$(PYTHON) -m manufacturing_intelligence.architecture --config configs/azure_architecture.yaml --overwrite

architecture-ci:
	$(PYTHON) -m manufacturing_intelligence.architecture --config configs/azure_architecture_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.architecture --config configs/azure_architecture_ci.yaml --validate-existing-run --output-directory .generated/ci/architecture --infra-directory .generated/ci/architecture/infra

validate-architecture:
	$(PYTHON) -m manufacturing_intelligence.architecture --config configs/azure_architecture.yaml --validate-existing-run

release:
	$(PYTHON) -m manufacturing_intelligence.release --config configs/release.yaml --overwrite

release-ci:
	$(PYTHON) -m manufacturing_intelligence.release --config configs/release_ci.yaml --overwrite
	$(PYTHON) -m manufacturing_intelligence.release --config configs/release_ci.yaml --validate-existing-run --output-directory .generated/ci/release

validate-release:
	$(PYTHON) -m manufacturing_intelligence.release --config configs/release.yaml --validate-existing-run

# Requires tracked portfolio evidence unchanged since the last `make genai` run.
# Use `make ingest-ci` (not `make ingest`) during automation; restore `reports/` and
# `data/interim/_metadata` if local ingest was run before validation.
validate-all: validate-generation validate-ingestion validate-forecast validate-inventory validate-quality-analytics validate-maintenance validate-monitoring validate-genai validate-dashboard validate-architecture validate-release

quality: verify-environment structure-check lint type-check test

clean:
	rm -rf .pytest_cache .ruff_cache .mypy_cache .coverage htmlcov build dist *.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
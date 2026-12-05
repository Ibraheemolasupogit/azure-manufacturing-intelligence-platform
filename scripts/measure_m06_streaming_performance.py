#!/usr/bin/env python3
"""Measure M06 streaming pipeline runtime and peak RSS in-process (M06A)."""

from __future__ import annotations

import json
import resource
import sys
import time
from pathlib import Path


def project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "pyproject.toml").is_file():
            return parent
    raise RuntimeError("Unable to locate repository root.")


def _peak_rss_bytes() -> int:
    usage = resource.getrusage(resource.RUSAGE_SELF)
    rss = usage.ru_maxrss
    if sys.platform == "darwin":
        return int(rss)
    return int(rss) * 1024


def main() -> int:
    root = project_root()
    config = root / "configs" / "industrial_streaming_ci.yaml"
    out_dir = root / ".generated" / "perf" / "streaming_ci"
    fault_telemetry = root / ".generated/ci/fault/raw/instrumented_equipment_health.jsonl"
    if not fault_telemetry.is_file():
        print(
            "Prerequisite missing: run `make generate-fault-ci` before performance measurement.",
            file=sys.stderr,
        )
        return 1
    from manufacturing_intelligence.industrial_streaming.pipeline import run_streaming_pipeline

    started = time.perf_counter()
    result = run_streaming_pipeline(
        config,
        output_directory=out_dir,
        overwrite=True,
    )
    elapsed = time.perf_counter() - started
    bronze_path = out_dir / "bronze" / "raw_deliveries.jsonl"
    dataset_bytes = bronze_path.stat().st_size if bronze_path.is_file() else 0
    peak_rss = _peak_rss_bytes()
    obs_path = result.observability_path
    throughput = None
    if obs_path.is_file():
        observability = json.loads(obs_path.read_text(encoding="utf-8"))
        throughput = observability.get("measured_throughput_events_per_second")
    report = {
        "measurement_method": "in_process_Python_resource.getrusage(RUSAGE_SELF).ru_maxrss",
        "platform": sys.platform,
        "config": str(config),
        "output_directory": str(out_dir),
        "dataset_bronze_bytes": dataset_bytes,
        "bronze_deliveries": result.bronze_records_written,
        "silver_accepted": result.silver_accepted,
        "elapsed_seconds": round(elapsed, 4),
        "peak_rss_bytes": peak_rss,
        "peak_rss_mib": round(peak_rss / (1024 * 1024), 3),
        "observability_throughput_eps": throughput,
        "limitations": (
            "RSS includes interpreter and imported libraries; not isolated to payload allocations. "
            "macOS ru_maxrss is bytes; Linux is kilobytes (converted here)."
        ),
    }
    out_report = root / ".generated" / "perf" / "streaming_ci_performance.json"
    out_report.parent.mkdir(parents=True, exist_ok=True)
    out_report.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

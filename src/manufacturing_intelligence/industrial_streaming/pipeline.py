"""End-to-end M06 streaming simulator and medallion pipeline."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, replace
from pathlib import Path

from manufacturing_intelligence.common.exceptions import DataContractError
from manufacturing_intelligence.industrial_streaming.bronze import (
    BronzeWriter,
    bronze_checksum,
    read_bronze_records,
)
from manufacturing_intelligence.industrial_streaming.checkpoint import (
    StreamingCheckpoint,
    save_checkpoint,
)
from manufacturing_intelligence.industrial_streaming.config import (
    IndustrialStreamingConfig,
    load_industrial_streaming_config,
)
from manufacturing_intelligence.industrial_streaming.contract import (
    STREAMING_EVENT_CONTRACT_VERSION,
)
from manufacturing_intelligence.industrial_streaming.gold import (
    build_gold_products,
    write_gold_products,
)
from manufacturing_intelligence.industrial_streaming.manifest import write_manifests
from manufacturing_intelligence.industrial_streaming.observability import (
    build_observability_report,
    processing_timer,
    write_observability_report,
)
from manufacturing_intelligence.industrial_streaming.recovery import (
    assert_resume_compatible,
    build_terminal_dispositions,
    canonical_gold_checksum,
    load_checkpoint_or_raise,
    material_replay_config_fingerprint,
    source_inputs_fingerprint,
)
from manufacturing_intelligence.industrial_streaming.silver import (
    SilverState,
    process_bronze_records,
    write_silver_products,
)
from manufacturing_intelligence.industrial_streaming.simulator import (
    build_delivery_plan,
    micro_batches,
)
from manufacturing_intelligence.industrial_streaming.sources import load_governed_events


@dataclass(frozen=True)
class StreamingPipelineResult:
    run_id: str
    manifest_path: Path
    observability_path: Path
    bronze_records_written: int
    silver_accepted: int
    interrupted: bool


def run_streaming_pipeline(
    config_path: Path | None = None,
    *,
    output_directory: Path | None = None,
    overwrite: bool | None = None,
    resume: bool = False,
) -> StreamingPipelineResult:
    config = load_industrial_streaming_config(config_path)
    if output_directory is not None:
        config = replace(config, paths=replace(config.paths, output_directory=output_directory))
    should_overwrite = overwrite if overwrite is not None else config.paths.overwrite
    out_dir = config.paths.output_directory
    if should_overwrite and out_dir.exists() and not resume:
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    checkpoint = load_checkpoint_or_raise(out_dir) if resume else None
    started = processing_timer()
    source_events = load_governed_events(
        config.sources,
        replay_seed=config.simulator.replay_seed,
    )
    if not source_events:
        raise DataContractError("No governed source events found for streaming replay")
    plan = build_delivery_plan(source_events, config.simulator)
    batches = micro_batches(plan, config.simulator.micro_batch_size)
    bronze_path = out_dir / "bronze" / "raw_deliveries.jsonl"
    if resume and checkpoint is not None:
        assert_resume_compatible(config, checkpoint, bronze_path=bronze_path)
    run_id = (
        checkpoint.replay_run_id
        if checkpoint
        else f"m06-{config.profile_version}-{config.simulator.replay_seed}"
    )
    start_batch = checkpoint.micro_batches_completed if checkpoint else 0
    writer = BronzeWriter(
        bronze_path=bronze_path,
        arrival_sequence=checkpoint.last_bronze_arrival_sequence if checkpoint else 0,
    )
    interrupted = False
    batches_completed = start_batch
    for batch_index, batch in enumerate(batches):
        if batch_index < start_batch:
            continue
        writer.append_deliveries(batch, replay_run_id=run_id, micro_batch_id=batch_index + 1)
        batches_completed = batch_index + 1
        save_checkpoint(
            out_dir,
            _streaming_checkpoint(
                config,
                run_id=run_id,
                writer=writer,
                bronze_path=bronze_path,
                batches_completed=batches_completed,
                silver_state=SilverState(),
                interrupted=False,
            ),
        )
        if (
            config.simulator.interrupt_after_batches is not None
            and batches_completed >= config.simulator.interrupt_after_batches
        ):
            interrupted = True
            save_checkpoint(
                out_dir,
                _streaming_checkpoint(
                    config,
                    run_id=run_id,
                    writer=writer,
                    bronze_path=bronze_path,
                    batches_completed=batches_completed,
                    silver_state=SilverState(),
                    interrupted=True,
                ),
                partial=True,
            )
            break
    bronze_records = read_bronze_records(bronze_path)
    silver_result = process_bronze_records(bronze_records, config.silver)
    silver_paths = write_silver_products(out_dir, silver_result, append_quarantine=False)
    gold_products, gold_payload = build_gold_products(
        silver_result.accepted_records,
        profile_version=config.profile_version,
        reference_time="2026-12-05T12:00:00Z",
    )
    _ = gold_products
    gold_paths = write_gold_products(out_dir, gold_payload)
    finished = processing_timer()
    terminal_dispositions = build_terminal_dispositions(
        bronze_records,
        silver_result.accepted_records,
        silver_result.quarantine_records,
        silver_result.state,
    )
    observability = build_observability_report(
        events_planned=len(plan),
        bronze_appended=len(bronze_records),
        silver_state=silver_result.state,
        silver_accepted=len(silver_result.accepted_records),
        silver_quarantined=len(silver_result.quarantine_records),
        gold_telemetry_rows=len(gold_payload["telemetry_rows"]),
        gold_accepted_events=len(silver_result.accepted_records),
        processing_started_perf=started,
        processing_finished_perf=finished,
        replay_outcome="interrupted" if interrupted else "completed",
        delivery_guarantee=(
            "Local simulator provides at-least-once delivery to bronze. "
            "Silver applies deterministic deduplication and conflict quarantine. "
            "Gold regeneration is deterministic for a fixed silver accepted set."
        ),
        terminal_dispositions=terminal_dispositions,
        canonical_gold_checksum=canonical_gold_checksum(out_dir),
    )
    observability_path = write_observability_report(out_dir, observability)
    artefact_paths = {
        "bronze_raw_deliveries": bronze_path,
        **{f"silver_{key}": path for key, path in silver_paths.items()},
        **{f"gold_{key}": path for key, path in gold_paths.items()},
    }
    lineage_records = [
        {
            "source": str(config.sources.telemetry_jsonl or ""),
            "target": str(gold_paths["observable_telemetry"]),
            "transformation": "bronze_append -> silver_validate -> gold_curate",
        }
    ]
    metadata = write_manifests(
        config,
        run_id=run_id,
        artefact_paths=artefact_paths,
        observability_path=observability_path,
        lineage_records=lineage_records,
    )
    save_checkpoint(
        out_dir,
        _streaming_checkpoint(
            config,
            run_id=run_id,
            writer=writer,
            bronze_path=bronze_path,
            batches_completed=batches_completed,
            silver_state=silver_result.state,
            interrupted=interrupted,
        ),
    )
    return StreamingPipelineResult(
        run_id=metadata.run_id,
        manifest_path=metadata.manifest_path,
        observability_path=observability_path,
        bronze_records_written=len(bronze_records),
        silver_accepted=len(silver_result.accepted_records),
        interrupted=interrupted,
    )


def _streaming_checkpoint(
    config: IndustrialStreamingConfig,
    *,
    run_id: str,
    writer: BronzeWriter,
    bronze_path: Path,
    batches_completed: int,
    silver_state: SilverState,
    interrupted: bool,
) -> StreamingCheckpoint:
    return StreamingCheckpoint(
        schema_version="1.0.0",
        replay_run_id=run_id,
        profile_version=config.profile_version,
        simulator_replay_seed=config.simulator.replay_seed,
        streaming_event_contract_version=STREAMING_EVENT_CONTRACT_VERSION,
        source_inputs_fingerprint=source_inputs_fingerprint(config.sources),
        material_replay_config_fingerprint=material_replay_config_fingerprint(config.simulator),
        last_bronze_arrival_sequence=writer.arrival_sequence,
        micro_batches_completed=batches_completed,
        bronze_checksum=bronze_checksum(bronze_path),
        silver_state=silver_state,
        interrupted=interrupted,
    )

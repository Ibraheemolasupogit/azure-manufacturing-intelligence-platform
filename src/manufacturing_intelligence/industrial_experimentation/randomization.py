"""Treatment assignment at machine (or cluster) grain."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np

from manufacturing_intelligence.industrial_experimentation.definitions import (
    EXPERIMENTAL_UNIT_MACHINE,
    TREATMENT_CONTROL,
    TREATMENT_INTERVENTION,
)


@dataclass(frozen=True)
class AssignmentRow:
    machine_id: str
    cluster_id: str
    treatment_arm: str
    randomization_unit: str
    assignment_seed: int
    allocation_probability_intervention: float


def build_machine_universe(machine_count: int, machines_per_cluster: int) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for index in range(machine_count):
        cluster_index = index // max(1, machines_per_cluster)
        rows.append(
            {
                "machine_id": f"MACH-EXP-{index:04d}",
                "cluster_id": f"LINE-EXP-{cluster_index:02d}",
            }
        )
    return rows


def assign_treatments(
    machine_count: int,
    *,
    machines_per_cluster: int,
    random_seed: int,
    allocation_probability_intervention: float = 0.5,
) -> list[AssignmentRow]:
    """Randomize at cluster when machines_per_cluster > 1, else at machine."""
    universe = build_machine_universe(machine_count, machines_per_cluster)
    rng = np.random.default_rng(random_seed)
    if machines_per_cluster > 1:
        clusters = sorted({row["cluster_id"] for row in universe})
        cluster_treatment: dict[str, str] = {}
        for cluster_id in clusters:
            draw = rng.random()
            cluster_treatment[cluster_id] = (
                TREATMENT_INTERVENTION
                if draw < allocation_probability_intervention
                else TREATMENT_CONTROL
            )
        unit = "cluster_id"
        assignments: list[AssignmentRow] = []
        for row in universe:
            arm = cluster_treatment[row["cluster_id"]]
            assignments.append(
                AssignmentRow(
                    machine_id=row["machine_id"],
                    cluster_id=row["cluster_id"],
                    treatment_arm=arm,
                    randomization_unit=unit,
                    assignment_seed=random_seed,
                    allocation_probability_intervention=allocation_probability_intervention,
                )
            )
        return assignments
    unit = EXPERIMENTAL_UNIT_MACHINE
    assignments = []
    for row in universe:
        draw = rng.random()
        arm = (
            TREATMENT_INTERVENTION
            if draw < allocation_probability_intervention
            else TREATMENT_CONTROL
        )
        assignments.append(
            AssignmentRow(
                machine_id=row["machine_id"],
                cluster_id=row["cluster_id"],
                treatment_arm=arm,
                randomization_unit=unit,
                assignment_seed=random_seed,
                allocation_probability_intervention=allocation_probability_intervention,
            )
        )
    return assignments


def write_assignment_manifest(path: Path, assignments: list[AssignmentRow]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload: dict[str, Any] = {
        "experimental_unit": (
            "cluster_id"
            if assignments and assignments[0].randomization_unit == "cluster_id"
            else "machine_id"
        ),
        "assignment_rows": [asdict(row) for row in assignments],
        "treatment_arms": [TREATMENT_CONTROL, TREATMENT_INTERVENTION],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")


def load_assignment_manifest(path: Path) -> list[AssignmentRow]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("assignment_rows", [])
    return [
        AssignmentRow(
            machine_id=str(item["machine_id"]),
            cluster_id=str(item["cluster_id"]),
            treatment_arm=str(item["treatment_arm"]),
            randomization_unit=str(item["randomization_unit"]),
            assignment_seed=int(item["assignment_seed"]),
            allocation_probability_intervention=float(item["allocation_probability_intervention"]),
        )
        for item in rows
    ]

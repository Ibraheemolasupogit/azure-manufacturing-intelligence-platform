"""Chronological partitioning for leakage-safe training, calibration, and evaluation."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd  # type: ignore[import-untyped]

from manufacturing_intelligence.common.exceptions import DataContractError


@dataclass(frozen=True)
class ChronologicalPartitionMetadata:
    """Inclusive/exclusive chronological boundaries in UTC."""

    train_start: str
    train_end: str
    calibration_start: str
    calibration_end: str
    evaluation_start: str
    evaluation_end: str
    time_field: str

    def to_dict(self) -> dict[str, str]:
        return {
            "train_start": self.train_start,
            "train_end": self.train_end,
            "calibration_start": self.calibration_start,
            "calibration_end": self.calibration_end,
            "evaluation_start": self.evaluation_start,
            "evaluation_end": self.evaluation_end,
            "time_field": self.time_field,
        }


@dataclass(frozen=True)
class AssetPartitionMetadata:
    """Known-asset evaluation vs unseen-asset holdout."""

    known_assets: tuple[str, ...]
    unseen_assets: tuple[str, ...]
    asset_field: str

    def to_dict(self) -> dict[str, object]:
        return {
            "known_assets": list(self.known_assets),
            "unseen_assets": list(self.unseen_assets),
            "asset_field": self.asset_field,
        }


def build_chronological_partitions(
    frame: pd.DataFrame,
    *,
    time_field: str = "observation_time",
    train_fraction: float = 0.5,
    calibration_fraction: float = 0.2,
) -> ChronologicalPartitionMetadata:
    """Derive non-overlapping chronological boundaries from sorted observation times."""
    if train_fraction <= 0 or calibration_fraction <= 0:
        raise DataContractError("Train and calibration fractions must be positive")
    if train_fraction + calibration_fraction >= 1.0:
        raise DataContractError("Train plus calibration fractions must be below 1.0")
    series = pd.to_datetime(frame[time_field], utc=True)
    times = series.sort_values().drop_duplicates().reset_index(drop=True)
    if len(times) < 3:
        raise DataContractError(
            f"Insufficient distinct timestamps for partitioning: {len(times)} found, 3 required"
        )
    train_end_index = max(1, int(len(times) * train_fraction)) - 1
    calibration_end_index = train_end_index + max(1, int(len(times) * calibration_fraction))
    if calibration_end_index >= len(times) - 1:
        calibration_end_index = len(times) - 2
    metadata = ChronologicalPartitionMetadata(
        train_start=_iso(times.iloc[0]),
        train_end=_iso(times.iloc[train_end_index]),
        calibration_start=_iso(times.iloc[train_end_index + 1]),
        calibration_end=_iso(times.iloc[calibration_end_index]),
        evaluation_start=_iso(times.iloc[calibration_end_index + 1]),
        evaluation_end=_iso(times.iloc[-1]),
        time_field=time_field,
    )
    return metadata


def partition_assets(
    frame: pd.DataFrame,
    *,
    asset_field: str = "machine_id",
    unseen_fraction: float = 0.0,
    random_seed: int = 0,
) -> AssetPartitionMetadata:
    """Hold out unseen assets for generalisation reporting."""
    if unseen_fraction < 0 or unseen_fraction >= 1.0:
        raise DataContractError("unseen_fraction must be in [0, 1)")
    assets = sorted(frame[asset_field].astype(str).unique())
    if unseen_fraction == 0.0 or len(assets) < 2:
        return AssetPartitionMetadata(
            known_assets=tuple(assets),
            unseen_assets=(),
            asset_field=asset_field,
        )
    rng = pd.Series(assets).sample(frac=unseen_fraction, random_state=random_seed, replace=False)
    unseen = tuple(sorted(str(item) for item in rng.tolist()))
    known = tuple(asset for asset in assets if asset not in unseen)
    if not known:
        raise DataContractError("Asset holdout would remove all known assets")
    return AssetPartitionMetadata(known_assets=known, unseen_assets=unseen, asset_field=asset_field)


def slice_partition(
    frame: pd.DataFrame,
    metadata: ChronologicalPartitionMetadata,
    name: str,
) -> pd.DataFrame:
    """Return rows for train, calibration, or evaluation partitions."""
    times = pd.to_datetime(frame[metadata.time_field], utc=True)
    if name == "train":
        mask = times <= pd.Timestamp(metadata.train_end, tz="UTC")
    elif name == "calibration":
        mask = (times >= pd.Timestamp(metadata.calibration_start, tz="UTC")) & (
            times <= pd.Timestamp(metadata.calibration_end, tz="UTC")
        )
    elif name == "evaluation":
        mask = times >= pd.Timestamp(metadata.evaluation_start, tz="UTC")
    else:
        raise ValueError(f"Unknown partition: {name}")
    return frame.loc[mask].copy()


def _iso(value: pd.Timestamp) -> str:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize("UTC")
    text = str(stamp.isoformat()).replace("+00:00", "Z")
    return text

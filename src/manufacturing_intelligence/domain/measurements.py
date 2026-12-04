"""Units of measure and sensor-type conventions."""

from __future__ import annotations

from typing import Final

PORTFOLIO_SENSOR_UNITS: Final[dict[str, str]] = {
    "vibration": "mm_s",
    "temperature": "celsius",
}

FACTORY_REFERENCE_SENSOR_UNITS: Final[dict[str, str]] = {
    **PORTFOLIO_SENSOR_UNITS,
    "pressure": "kpa",
    "rpm": "rpm",
}

QUALITY_METRIC_UNITS: Final[dict[str, str]] = {
    "diameter_mm": "millimetres",
    "surface_finish_ra": "micrometres",
    "torque_nm": "nm",
}

MEASUREMENT_UNIT_ALIASES: Final[dict[str, str]] = {
    "mm/s": "mm_s",
    "celsius": "celsius",
    "C": "celsius",
}

PORTFOLIO_SENSOR_RANGES: Final[dict[str, tuple[float, float]]] = {
    "vibration": (0.0, 25.0),
    "temperature": (-20.0, 200.0),
}


def expected_sensor_unit(
    sensor_type: str,
    *,
    include_factory_reference: bool = False,
) -> str | None:
    """Return the canonical unit for a sensor type in the portfolio or factory profile."""
    if include_factory_reference:
        catalog = FACTORY_REFERENCE_SENSOR_UNITS
    else:
        catalog = PORTFOLIO_SENSOR_UNITS
    return catalog.get(sensor_type)


def canonical_unit(unit: str) -> str:
    """Normalise unit strings for comparison."""
    return MEASUREMENT_UNIT_ALIASES.get(unit, unit)


def measurement_in_range(sensor_type: str, value: float) -> bool:
    """Portfolio soft bounds for telemetry sanity checks (not physics models)."""
    bounds = PORTFOLIO_SENSOR_RANGES.get(sensor_type)
    if bounds is None:
        return True
    lower, upper = bounds
    return lower <= value <= upper

"""Matched multi-refrigerant performance comparisons.

Comparisons are restricted to identical operating inputs.
Performance rankings do not imply commercial suitability
or verified equipment feasibility.
"""

from __future__ import annotations

import math

from collections.abc import Mapping
from dataclasses import dataclass
from numbers import Real

from geothermal_hthp.heat_pumps.screening import (
    as_boolean,
)


DEFAULT_FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

OPERATING_FIELDS = (
    "evaporation_temperature_C",
    "condensation_temperature_C",
    "compressor_isentropic_efficiency",
    "superheat_K",
    "subcooling_K",
    "source_temperature_C",
    "industrial_temperature_C",
    "motor_efficiency",
    "heating_capacity_kW",
    "reference_temperature_K",
    "screen_source_temperature_C",
    "screen_industrial_temperature_C",
    "screen_source_approach_K",
    "screen_delivery_approach_K",
    "screen_maximum_superheat_K",
    "screen_required_phase_clearance_K",
)

METRIC_DIRECTIONS = (
    ("COP_electric", "max"),
    ("compressor_electric_power_kW", "min"),
    ("pressure_ratio", "min"),
    ("compressor_discharge_temperature_C", "min"),
    ("refrigerant_mass_flow_kg_s", "min"),
    ("suction_volume_flow_m3_h", "min"),
    ("two_component_exergy_destruction_kW", "min"),
)


def finite_float(value, name):
    """Convert numeric CSV or Python inputs safely."""

    if isinstance(value, bool):
        raise ValueError(f"{name} cannot be boolean.")

    try:
        result = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Invalid numeric value for {name}."
        ) from error

    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite.")

    return result


@dataclass(frozen=True)
class ComparisonDesign:
    """Configuration for matched refrigerant comparisons."""

    fluids: tuple[str, ...] = DEFAULT_FLUIDS

    reference_fluid: str = "R1233zd(E)"

    phase_clearance_K: float = 0.0

    relative_tie_tolerance: float = 1e-10

    absolute_tie_tolerance: float = 1e-10

    def __post_init__(self):

        if not isinstance(self.fluids, tuple):
            raise TypeError("fluids must be a tuple.")

        if len(self.fluids) < 2:
            raise ValueError(
                "At least two refrigerants are required."
            )

        if len(set(self.fluids)) != len(self.fluids):
            raise ValueError("Duplicate refrigerants.")

        if not all(
            fluid in DEFAULT_FLUIDS
            for fluid in self.fluids
        ):
            raise ValueError("Unsupported refrigerant.")

        if self.reference_fluid not in self.fluids:
            raise ValueError(
                "Reference refrigerant must be included."
            )

        for name in (
            "phase_clearance_K",
            "relative_tie_tolerance",
            "absolute_tie_tolerance",
        ):

            value = getattr(self, name)

            if (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not math.isfinite(value)
                or value < 0
            ):
                raise ValueError(
                    f"Invalid nonnegative value: {name}"
                )


def operating_key(record):
    """Exact Binary64 identity of matched conditions."""

    if not isinstance(record, Mapping):
        raise TypeError("record must be a mapping.")

    return tuple(
        finite_float(
            record[field], field
        ).hex()
        for field in OPERATING_FIELDS
    )


def group_operating_points(records, design=None):
    """Group refrigerants by identical operating inputs."""

    if design is None:
        design = ComparisonDesign()

    if not isinstance(design, ComparisonDesign):
        raise TypeError(
            "design must be ComparisonDesign."
        )

    groups = {}

    for record in records:

        fluid = record["fluid"]

        if fluid not in design.fluids:
            continue

        key = operating_key(record)

        group = groups.setdefault(key, {})

        if fluid in group:
            raise ValueError(
                f"Duplicate refrigerant at matched point: {fluid}"
            )

        group[fluid] = record

    return groups


def point_accepted(record, design):
    """Apply additional clearance to an accepted screen.

    A previously applied clearance cannot be relaxed
    using stored screening results.
    """

    previous_clearance = finite_float(
        record["screen_required_phase_clearance_K"],
        "screen_required_phase_clearance_K",
    )

    if design.phase_clearance_K < previous_clearance:
        raise ValueError(
            "Cannot relax previously applied phase clearance."
        )

    if not as_boolean(
        record["integrated_screen_pass"]
    ):
        return False

    margin = finite_float(
        record["operating_phase_clearance_K"],
        "operating_phase_clearance_K",
    )

    return (
        margin > 0.0
        and margin >= design.phase_clearance_K
    )


def common_status(group, design=None):
    """Classify a matched operating point."""

    if design is None:
        design = ComparisonDesign()

    complete = all(
        fluid in group
        for fluid in design.fluids
    )

    if not complete:

        return {
            "complete": False,
            "common_cycle_valid": False,
            "common_screen_pass": False,
        }

    keys = {
        operating_key(group[fluid])
        for fluid in design.fluids
    }

    if len(keys) != 1:
        raise ValueError(
            "Operating conditions are not identical."
        )

    common_valid = all(
        group[fluid]["calculation_status"]
        == "COMPLETED"
        and as_boolean(group[fluid]["cycle_valid"])
        for fluid in design.fluids
    )

    common_screen = (
        common_valid
        and all(
            point_accepted(group[fluid], design)
            for fluid in design.fluids
        )
    )

    return {
        "complete": True,
        "common_cycle_valid": common_valid,
        "common_screen_pass": common_screen,
    }


def compare_operating_point(group, design=None):
    """Compare metrics only inside the common screen."""

    if design is None:
        design = ComparisonDesign()

    status = common_status(group, design)

    if not status["common_screen_pass"]:
        raise ValueError(
            "Point is outside the common accepted domain."
        )

    keys = {
        operating_key(group[fluid])
        for fluid in design.fluids
    }

    if len(keys) != 1:
        raise ValueError(
            "Operating conditions are not identical."
        )

    reference = group[design.reference_fluid]

    result = []

    for metric, direction in METRIC_DIRECTIONS:

        values = {
            fluid: finite_float(
                group[fluid][metric], metric
            )
            for fluid in design.fluids
        }

        best = (
            max(values.values())
            if direction == "max"
            else min(values.values())
        )

        winners = tuple(
            fluid
            for fluid in design.fluids
            if math.isclose(
                values[fluid],
                best,
                rel_tol=design.relative_tie_tolerance,
                abs_tol=design.absolute_tie_tolerance,
            )
        )

        reference_value = finite_float(
            reference[metric], metric
        )

        for fluid in design.fluids:

            value = values[fluid]

            difference = value - reference_value

            # Celsius is not a ratio-scale temperature.
            # Do not calculate relative Celsius differences.

            relative = None

            if (
                metric != "compressor_discharge_temperature_C"
                and reference_value != 0.0
            ):

                relative = (
                    100.0
                    * difference
                    / abs(reference_value)
                )

            result.append({
                "fluid": fluid,
                "metric": metric,
                "preferred_direction": direction,
                "value": value,
                "reference_fluid": design.reference_fluid,
                "reference_value": reference_value,
                "difference_from_reference": difference,
                "relative_difference_percent": relative,
                "is_winner": fluid in winners,
                "winner_count": len(winners),
                "winning_fluids": ";".join(winners),
            })

    return result


def iter_common_comparisons(records, design=None):
    """Yield comparisons for matched accepted points."""

    if design is None:
        design = ComparisonDesign()

    groups = group_operating_points(
        records, design
    )

    for key, group in groups.items():

        status = common_status(group, design)

        if not status["common_screen_pass"]:
            continue

        yield {
            "operating_key": key,
            "status": status,
            "comparisons": compare_operating_point(
                group, design
            ),
        }

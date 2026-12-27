"""Configurable preliminary thermal operating envelope.

The phase boundary is a thermodynamic discharge threshold,
not a manufacturer-approved compressor operating limit.

Temperature approaches provide preliminary screening,
not complete heat-exchanger feasibility.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from numbers import Real

from geothermal_hthp.heat_pumps.phase_boundary import (
    BoundaryDesign,
    BoundarySolver,
    solve_phase_boundary,
)


MODEL_SUPERHEAT_LIMIT_K = 40.0
PHASE_MARGIN_TOLERANCE_J_KG = 0.001


def _finite_real(name, value):
    if (
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not math.isfinite(float(value))
    ):
        raise ValueError(
            f"{name} must be a finite real number."
        )

    return float(value)


@dataclass(frozen=True)
class ThermalEnvelopeDesign:
    """Preliminary source and sink temperature constraints."""

    source_temperature_C: float = 80.0
    industrial_temperature_C: float = 120.0
    source_approach_K: float = 5.0
    delivery_approach_K: float = 5.0
    phase_clearance_K: float = 0.0
    maximum_superheat_K: float = 40.0

    def __post_init__(self):
        for name in (
            "source_temperature_C",
            "industrial_temperature_C",
            "source_approach_K",
            "delivery_approach_K",
            "phase_clearance_K",
            "maximum_superheat_K",
        ):
            value = _finite_real(
                name, getattr(self, name)
            )

            object.__setattr__(
                self, name, value
            )

        if self.source_temperature_C <= -273.15:
            raise ValueError(
                "Source temperature must exceed absolute zero."
            )

        if self.industrial_temperature_C <= -273.15:
            raise ValueError(
                "Industrial temperature must exceed absolute zero."
            )

        if self.source_approach_K <= 0.0:
            raise ValueError(
                "Source approach must be positive."
            )

        if self.delivery_approach_K <= 0.0:
            raise ValueError(
                "Delivery approach must be positive."
            )

        if self.phase_clearance_K < 0.0:
            raise ValueError(
                "Phase clearance cannot be negative."
            )

        if not (
            0.0 < self.maximum_superheat_K
            <= MODEL_SUPERHEAT_LIMIT_K
        ):
            raise ValueError(
                "Maximum superheat must be in (0, 40] K."
            )


def evaluate_thermal_envelope(
    boundary_design,
    thermal_design,
    boundary_result,
    solver,
):
    """Evaluate constraints using an existing phase boundary.

    The supplied boundary result and solver must correspond
    to the same fluid and operating conditions.

    A zero-width interval is not accepted as a positive
    operating envelope.
    """

    if not isinstance(
        boundary_design, BoundaryDesign
    ):
        raise TypeError(
            "boundary_design must be BoundaryDesign."
        )

    if not isinstance(
        thermal_design, ThermalEnvelopeDesign
    ):
        raise TypeError(
            "thermal_design must be ThermalEnvelopeDesign."
        )

    te = float(
        boundary_design.evaporation_temperature_C
    )

    tc = float(
        boundary_design.condensation_temperature_C
    )

    eta = float(
        boundary_design.compressor_isentropic_efficiency
    )

    source_limit = (
        thermal_design.source_temperature_C
        - te
        - thermal_design.source_approach_K
    )

    delivery_margin = (
        tc
        - thermal_design.industrial_temperature_C
        - thermal_design.delivery_approach_K
    )

    upper_limit = min(
        source_limit,
        thermal_design.maximum_superheat_K,
    )

    classification = boundary_result[
        "boundary_classification"
    ]

    threshold = boundary_result[
        "boundary_superheat_K"
    ]

    boundary_resolved = (
        classification in {
            "BOUNDARY_RESOLVED",
            "VAPOUR_AT_ZERO_SUPERHEAT",
        }
        and threshold is not None
        and math.isfinite(float(threshold))
        and bool(
            boundary_result[
                "sampled_monotonic_margin"
            ]
        )
    )

    lower_limit = None
    window = None
    endpoint_margin = None
    endpoint_vapour = False

    if boundary_resolved:
        threshold = float(threshold)

        lower_limit = (
            threshold
            + thermal_design.phase_clearance_K
        )

        window = upper_limit - lower_limit

        if (
            0.0 <= upper_limit
            <= MODEL_SUPERHEAT_LIMIT_K
        ):
            te_k = te + 273.15
            tc_k = tc + 273.15

            endpoint_margin = float(
                solver.margin(
                    te_k,
                    tc_k,
                    eta,
                    upper_limit,
                )
            )

            flash = solver.flash(
                te_k,
                tc_k,
                eta,
                upper_limit,
            )

            endpoint_vapour = (
                bool(flash["vapour_endpoint"])
                and endpoint_margin
                > PHASE_MARGIN_TOLERANCE_J_KG
            )

    sink_pass = delivery_margin >= 0.0

    positive_window = (
        window is not None
        and window > 0.0
    )

    source_pass = (
        boundary_resolved
        and positive_window
        and endpoint_vapour
    )

    accepted = bool(
        source_pass and sink_pass
    )

    if not boundary_resolved:
        status = "BOUNDARY_UNRESOLVED"

    elif source_limit < 0.0:
        status = "SOURCE_TEMPERATURE_INSUFFICIENT"

    elif not sink_pass:
        status = "DELIVERY_TEMPERATURE_INSUFFICIENT"

    elif not positive_window:
        status = "NO_POSITIVE_SUPERHEAT_WINDOW"

    elif not endpoint_vapour:
        status = "VAPOUR_ENDPOINT_NOT_VERIFIED"

    else:
        status = "PRELIMINARY_ENVELOPE_PASS"

    return {
        "fluid":
            boundary_design.fluid,

        "evaporation_temperature_C":
            te,

        "condensation_temperature_C":
            tc,

        "compressor_isentropic_efficiency":
            eta,

        "source_temperature_C":
            thermal_design.source_temperature_C,

        "industrial_temperature_C":
            thermal_design.industrial_temperature_C,

        "source_approach_K":
            thermal_design.source_approach_K,

        "delivery_approach_K":
            thermal_design.delivery_approach_K,

        "phase_clearance_K":
            thermal_design.phase_clearance_K,

        "maximum_modelled_superheat_K":
            thermal_design.maximum_superheat_K,

        "boundary_classification":
            classification,

        "boundary_resolved":
            bool(boundary_resolved),

        "boundary_superheat_K":
            threshold,

        "source_maximum_superheat_K":
            source_limit,

        "effective_maximum_superheat_K":
            upper_limit,

        "required_minimum_superheat_K":
            lower_limit,

        "superheat_window_K":
            window,

        "delivery_temperature_margin_K":
            delivery_margin,

        "upper_endpoint_margin_J_kg":
            endpoint_margin,

        "upper_endpoint_vapour":
            endpoint_vapour,

        "positive_superheat_window":
            bool(positive_window),

        "source_temperature_screen_pass":
            bool(source_pass),

        "delivery_temperature_screen_pass":
            bool(sink_pass),

        "preliminary_envelope_pass":
            accepted,

        "envelope_classification":
            status,

        "heat_exchanger_feasibility_verified":
            False,

        "compressor_operating_limit_verified":
            False,
    }


def solve_thermal_envelope(
    boundary_design,
    thermal_design=None,
):
    """Solve a phase boundary and its configurable envelope."""

    if not isinstance(
        boundary_design, BoundaryDesign
    ):
        raise TypeError(
            "boundary_design must be BoundaryDesign."
        )

    if thermal_design is None:
        thermal_design = ThermalEnvelopeDesign()

    if not isinstance(
        thermal_design, ThermalEnvelopeDesign
    ):
        raise TypeError(
            "thermal_design must be ThermalEnvelopeDesign."
        )

    boundary = solve_phase_boundary(
        boundary_design
    )

    solver = BoundarySolver(
        boundary_design.fluid
    )

    try:
        return evaluate_thermal_envelope(
            boundary_design,
            thermal_design,
            boundary,
            solver,
        )

    finally:
        solver.clear_cache()

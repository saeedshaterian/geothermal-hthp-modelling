"""Integrated preliminary thermal and phase screening.

This module combines calculated cycle results with
continuous discharge phase boundaries.

It does not establish heat exchanger feasibility,
compressor operating limits or equipment safety.
"""

from __future__ import annotations

import math

from collections.abc import Mapping

from geothermal_hthp.heat_pumps.phase_boundary import (
    BoundaryDesign,
    solve_phase_boundary,
)

from geothermal_hthp.heat_pumps.thermal_envelope import (
    ThermalEnvelopeDesign,
)


RESOLVED_BOUNDARIES = frozenset({
    "BOUNDARY_RESOLVED",
    "VAPOUR_AT_ZERO_SUPERHEAT",
})


def as_boolean(value):
    """Decode boolean values without truthy-string errors."""

    if isinstance(value, bool):
        return value

    if isinstance(value, str):
        token = value.strip().lower()

        if token in {"true", "1"}:
            return True

        if token in {"false", "0"}:
            return False

    raise ValueError(
        f"Invalid boolean value: {value!r}"
    )


def boundary_key(record):
    """Exact floating-point identity for boundary inputs."""

    return (
        str(record["fluid"]),
        float(
            record["evaporation_temperature_C"]
        ).hex(),
        float(
            record["condensation_temperature_C"]
        ).hex(),
        float(
            record["compressor_isentropic_efficiency"]
        ).hex(),
    )


def screen_cycle(
    cycle_result,
    thermal_design=None,
    boundary_result=None,
):
    """Evaluate one cycle under configurable constraints.

    If a boundary result is supplied, its provenance
    must correspond to the same fluid, evaporation
    temperature, condensation temperature and efficiency.

    The batch interface obtains boundary results directly
    from the public phase-boundary solver.
    """

    if not isinstance(cycle_result, Mapping):
        raise TypeError(
            "cycle_result must be a mapping."
        )

    row = cycle_result

    if thermal_design is None:
        source_approach = row.get("source_approach_K", 5.0)
        delivery_approach = row.get("delivery_approach_K", 5.0)

        if isinstance(source_approach, str):
            source_approach = float(source_approach)

        if isinstance(delivery_approach, str):
            delivery_approach = float(delivery_approach)

        thermal_design = ThermalEnvelopeDesign(
            source_approach_K=source_approach,
            delivery_approach_K=delivery_approach,
            source_temperature_C=float(
                row["source_temperature_C"]
            ),
            industrial_temperature_C=float(
                row["industrial_temperature_C"]
            ),
        )

    if not isinstance(
        thermal_design, ThermalEnvelopeDesign
    ):
        raise TypeError(
            "thermal_design must be ThermalEnvelopeDesign."
        )

    te = float(row["evaporation_temperature_C"])
    tc = float(row["condensation_temperature_C"])
    sh = float(row["superheat_K"])

    eta = float(
        row["compressor_isentropic_efficiency"]
    )

    if not all(
        math.isfinite(value)
        for value in (te, tc, sh, eta)
    ):
        raise ValueError(
            "Operating parameters must be finite."
        )

    completed = (
        row["calculation_status"] == "COMPLETED"
    )

    cycle_valid = as_boolean(
        row["cycle_valid"]
    )

    vapour_endpoint = as_boolean(
        row["actual_vapour_endpoint"]
    )

    source_margin = (
        thermal_design.source_temperature_C
        - te
        - sh
        - thermal_design.source_approach_K
    )

    delivery_margin = (
        tc
        - thermal_design.industrial_temperature_C
        - thermal_design.delivery_approach_K
    )

    source_pass = source_margin >= 0.0

    delivery_pass = delivery_margin >= 0.0

    cap_pass = (
        0.0 < sh
        <= thermal_design.maximum_superheat_K
    )

    legacy_screen = (
        completed
        and cycle_valid
        and vapour_endpoint
        and source_pass
        and delivery_pass
    )

    boundary_resolved = False
    boundary_classification = "NOT_EVALUATED"

    threshold = None
    phase_margin = None
    phase_pass = False

    if completed and cycle_valid:

        if boundary_result is None:

            boundary_result = solve_phase_boundary(
                BoundaryDesign(
                    fluid=row["fluid"],
                    evaporation_temperature_C=te,
                    condensation_temperature_C=tc,
                    compressor_isentropic_efficiency=eta,
                )
            )

        boundary_classification = str(
            boundary_result["boundary_classification"]
        )

        raw_threshold = boundary_result[
            "boundary_superheat_K"
        ]

        if raw_threshold not in (None, ""):

            threshold = float(raw_threshold)

            boundary_resolved = (
                math.isfinite(threshold)
                and threshold >= 0.0
                and boundary_classification
                in RESOLVED_BOUNDARIES
                and as_boolean(
                    boundary_result[
                        "sampled_monotonic_margin"
                    ]
                )
            )

        if boundary_resolved:

            phase_margin = sh - threshold

            phase_pass = (
                vapour_endpoint
                and phase_margin > 0.0
                and phase_margin
                >= thermal_design.phase_clearance_K
            )

    reasons = []

    if not completed:
        reasons.append(
            "CYCLE_NOT_COMPLETED"
        )

    if not cycle_valid:
        reasons.append(
            "INVALID_THERMODYNAMIC_CYCLE"
        )

    if not vapour_endpoint:
        reasons.append(
            "NON_VAPOUR_DISCHARGE"
        )

    if not source_pass:
        reasons.append(
            "INSUFFICIENT_SOURCE_TEMPERATURE"
        )

    if not delivery_pass:
        reasons.append(
            "INSUFFICIENT_DELIVERY_TEMPERATURE"
        )

    if not cap_pass:
        reasons.append(
            "SUPERHEAT_OUTSIDE_MODELLED_RANGE"
        )

    if completed and cycle_valid:

        if not boundary_resolved:
            reasons.append(
                "UNRESOLVED_PHASE_BOUNDARY"
            )

        elif not phase_pass:
            reasons.append(
                "INSUFFICIENT_PHASE_CLEARANCE"
            )

    accepted = (
        legacy_screen
        and cap_pass
        and boundary_resolved
        and phase_pass
    )

    return {
        "screen_source_temperature_C":
            thermal_design.source_temperature_C,

        "screen_industrial_temperature_C":
            thermal_design.industrial_temperature_C,

        "screen_source_approach_K":
            thermal_design.source_approach_K,

        "screen_delivery_approach_K":
            thermal_design.delivery_approach_K,

        "screen_required_phase_clearance_K":
            thermal_design.phase_clearance_K,

        "screen_maximum_superheat_K":
            thermal_design.maximum_superheat_K,

        "source_temperature_margin_K":
            source_margin,

        "delivery_temperature_margin_K":
            delivery_margin,

        "source_temperature_screen_pass":
            source_pass,

        "delivery_temperature_screen_pass":
            delivery_pass,

        "modelled_superheat_range_pass":
            cap_pass,

        "legacy_thermal_phase_screen_pass":
            legacy_screen,

        "screen_boundary_classification":
            boundary_classification,

        "screen_boundary_resolved":
            boundary_resolved,

        "screen_boundary_superheat_K":
            threshold,

        "operating_phase_clearance_K":
            phase_margin,

        "operating_phase_clearance_pass":
            phase_pass,

        "integrated_screen_pass":
            accepted,

        "screening_classification":
            "ACCEPTED" if accepted else "REJECTED",

        "screening_rejection_reasons":
            ";".join(reasons),

        "heat_exchanger_feasibility_verified":
            False,

        "compressor_operating_limits_verified":
            False,
    }


def iter_screened_results(
    cycle_results,
    thermal_design=None,
):
    """Screen a sequence while caching phase boundaries."""

    cache = {}

    for row in cycle_results:

        boundary = None

        if (
            row["calculation_status"] == "COMPLETED"
            and as_boolean(row["cycle_valid"])
        ):

            key = boundary_key(row)

            if key not in cache:

                cache[key] = solve_phase_boundary(
                    BoundaryDesign(
                        fluid=row["fluid"],

                        evaporation_temperature_C=float(
                            row["evaporation_temperature_C"]
                        ),

                        condensation_temperature_C=float(
                            row["condensation_temperature_C"]
                        ),

                        compressor_isentropic_efficiency=float(
                            row[
                                "compressor_isentropic_efficiency"
                            ]
                        ),
                    )
                )

            boundary = cache[key]

        result = screen_cycle(
            row,
            thermal_design=thermal_design,
            boundary_result=boundary,
        )

        yield {
            **row,
            **result,
        }

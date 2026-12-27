"""
Permanent tests for configurable thermal operating envelopes.

The tests cover geothermal source temperature constraints,
industrial delivery constraints, phase clearance, modelled
superheat limits and input validation.

A preliminary thermal envelope is not a verified heat
exchanger design or compressor operating envelope.
"""

from __future__ import annotations

import math

from dataclasses import FrozenInstanceError, replace

import pytest

from geothermal_hthp.heat_pumps.phase_boundary import (
    BoundaryDesign,
    BoundarySolver,
    solve_phase_boundary,
)

from geothermal_hthp.heat_pumps.thermal_envelope import (
    ThermalEnvelopeDesign,
    evaluate_thermal_envelope,
    solve_thermal_envelope,
)


FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

REFERENCE_BOUNDARIES = {
    "R1233zd(E)": 0.1044134864,
    "R1336mzz(Z)": 13.4258074771,
    "R245fa": 2.3876997628,
}

CLEARANCE_LEVELS = (
    0.0,
    0.5,
    1.0,
    2.0,
    3.0,
    5.0,
)

REL_TOL = 1e-8
ABS_TOL = 1e-7


def assert_close(actual, expected):

    assert math.isclose(
        actual,
        expected,
        rel_tol=REL_TOL,
        abs_tol=ABS_TOL,
    ), (
        f"Expected {expected!r}, "
        f"received {actual!r}"
    )


@pytest.fixture(scope="module")
def baseline_thermal_design():

    return ThermalEnvelopeDesign()


@pytest.fixture(scope="module")
def baseline_boundary_results():

    return {
        fluid: solve_phase_boundary(
            BoundaryDesign(fluid=fluid)
        )
        for fluid in FLUIDS
    }


@pytest.fixture(scope="module")
def baseline_envelopes():

    return {
        fluid: solve_thermal_envelope(
            BoundaryDesign(fluid=fluid),
            ThermalEnvelopeDesign(),
        )
        for fluid in FLUIDS
    }


@pytest.fixture
def evaluate_case(
    baseline_boundary_results,
):

    def evaluate(fluid, thermal_design):

        boundary_design = BoundaryDesign(
            fluid=fluid
        )

        solver = BoundarySolver(fluid)

        try:

            return evaluate_thermal_envelope(
                boundary_design,
                thermal_design,
                baseline_boundary_results[fluid],
                solver,
            )

        finally:

            solver.clear_cache()

    return evaluate


# ============================================================
# DESIGN CONTRACT
# ============================================================


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("source_temperature_C", 80.0),
        ("industrial_temperature_C", 120.0),
        ("source_approach_K", 5.0),
        ("delivery_approach_K", 5.0),
        ("phase_clearance_K", 0.0),
        ("maximum_superheat_K", 40.0),
    ],
)
def test_default_thermal_design(
    baseline_thermal_design,
    field,
    expected,
):

    assert getattr(
        baseline_thermal_design,
        field,
    ) == expected


def test_thermal_design_is_immutable(
    baseline_thermal_design,
):

    with pytest.raises(FrozenInstanceError):

        baseline_thermal_design.source_temperature_C = 90.0


# ============================================================
# BASELINE NUMERICAL REGRESSION
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_boundary_value(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert result["boundary_resolved"]

    assert_close(
        result["boundary_superheat_K"],
        REFERENCE_BOUNDARIES[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_source_limit(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert_close(
        result["source_maximum_superheat_K"],
        15.0,
    )

    assert_close(
        result["effective_maximum_superheat_K"],
        15.0,
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_minimum_superheat(
    baseline_envelopes,
    fluid,
):

    assert_close(
        baseline_envelopes[fluid][
            "required_minimum_superheat_K"
        ],
        REFERENCE_BOUNDARIES[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_superheat_window(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert_close(
        result["superheat_window_K"],
        15.0 - REFERENCE_BOUNDARIES[fluid],
    )

    assert result["positive_superheat_window"]


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_delivery_margin(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert_close(
        result["delivery_temperature_margin_K"],
        0.0,
    )

    assert result[
        "delivery_temperature_screen_pass"
    ]


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_upper_endpoint(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert result["upper_endpoint_vapour"]

    assert (
        result["upper_endpoint_margin_J_kg"]
        > 0.001
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_envelope_accepted(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert result[
        "source_temperature_screen_pass"
    ]

    assert result[
        "delivery_temperature_screen_pass"
    ]

    assert result["preliminary_envelope_pass"]


@pytest.mark.parametrize("fluid", FLUIDS)
def test_equipment_feasibility_not_claimed(
    baseline_envelopes,
    fluid,
):

    result = baseline_envelopes[fluid]

    assert not result[
        "heat_exchanger_feasibility_verified"
    ]

    assert not result[
        "compressor_operating_limit_verified"
    ]


def test_thermal_envelope_schema(
    baseline_envelopes,
):

    expected = {
        "fluid",
        "evaporation_temperature_C",
        "condensation_temperature_C",
        "compressor_isentropic_efficiency",
        "source_temperature_C",
        "industrial_temperature_C",
        "source_approach_K",
        "delivery_approach_K",
        "phase_clearance_K",
        "maximum_modelled_superheat_K",
        "boundary_classification",
        "boundary_resolved",
        "boundary_superheat_K",
        "source_maximum_superheat_K",
        "effective_maximum_superheat_K",
        "required_minimum_superheat_K",
        "superheat_window_K",
        "delivery_temperature_margin_K",
        "upper_endpoint_margin_J_kg",
        "upper_endpoint_vapour",
        "positive_superheat_window",
        "source_temperature_screen_pass",
        "delivery_temperature_screen_pass",
        "preliminary_envelope_pass",
        "envelope_classification",
        "heat_exchanger_feasibility_verified",
        "compressor_operating_limit_verified",
    }

    assert set(
        baseline_envelopes["R1233zd(E)"]
    ) == expected


# ============================================================
# CONFIGURABLE PHASE CLEARANCE
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "clearance",
    CLEARANCE_LEVELS,
)
def test_phase_clearance_window(
    evaluate_case,
    fluid,
    clearance,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            phase_clearance_K=clearance
        ),
    )

    expected_minimum = (
        REFERENCE_BOUNDARIES[fluid]
        + clearance
    )

    expected_window = (
        15.0 - expected_minimum
    )

    assert_close(
        result["required_minimum_superheat_K"],
        expected_minimum,
    )

    assert_close(
        result["superheat_window_K"],
        expected_window,
    )

    assert (
        result["positive_superheat_window"]
        == (expected_window > 0.0)
    )

    assert (
        result["preliminary_envelope_pass"]
        == (expected_window > 0.0)
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_clearance_monotonicity(
    evaluate_case,
    fluid,
):

    windows = []

    acceptance = []

    for clearance in CLEARANCE_LEVELS:

        result = evaluate_case(
            fluid,
            ThermalEnvelopeDesign(
                phase_clearance_K=clearance
            ),
        )

        windows.append(
            result["superheat_window_K"]
        )

        acceptance.append(
            result["preliminary_envelope_pass"]
        )

    for left, right in zip(
        windows[:-1],
        windows[1:],
        strict=True,
    ):

        assert right <= left

    for left, right in zip(
        acceptance[:-1],
        acceptance[1:],
        strict=True,
    ):

        assert not (
            not left and right
        )


def test_alternative_refrigerant_clearance_rejection(
    evaluate_case,
):

    result = evaluate_case(
        "R1336mzz(Z)",
        ThermalEnvelopeDesign(
            phase_clearance_K=2.0
        ),
    )

    assert result["superheat_window_K"] < 0.0

    assert not result["positive_superheat_window"]

    assert not result["preliminary_envelope_pass"]


# ============================================================
# GEOTHERMAL SOURCE TEMPERATURE
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "source_temperature",
    [60.0, 65.0, 70.0, 75.0, 80.0, 90.0, 110.0],
)
def test_configurable_source_temperature(
    evaluate_case,
    fluid,
    source_temperature,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            source_temperature_C=source_temperature,
        ),
    )

    source_limit = (
        source_temperature - 60.0 - 5.0
    )

    effective_limit = min(
        source_limit,
        40.0,
    )

    assert_close(
        result["source_maximum_superheat_K"],
        source_limit,
    )

    assert_close(
        result["effective_maximum_superheat_K"],
        effective_limit,
    )

    assert_close(
        result["superheat_window_K"],
        effective_limit
        - REFERENCE_BOUNDARIES[fluid],
    )

    expected = (
        effective_limit
        > REFERENCE_BOUNDARIES[fluid]
    )

    assert (
        result["preliminary_envelope_pass"]
        == expected
    )


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "approach",
    [2.0, 5.0, 10.0, 15.0, 20.0, 25.0],
)
def test_configurable_source_approach(
    evaluate_case,
    fluid,
    approach,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            source_approach_K=approach
        ),
    )

    expected_limit = (
        80.0 - 60.0 - approach
    )

    assert_close(
        result["source_maximum_superheat_K"],
        expected_limit,
    )

    assert (
        result["preliminary_envelope_pass"]
        == (
            expected_limit
            > REFERENCE_BOUNDARIES[fluid]
        )
    )


# ============================================================
# INDUSTRIAL DELIVERY TEMPERATURE
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "industrial_temperature",
    [110.0, 115.0, 120.0, 121.0, 125.0, 130.0],
)
def test_configurable_delivery_temperature(
    evaluate_case,
    fluid,
    industrial_temperature,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            industrial_temperature_C=industrial_temperature,
        ),
    )

    expected_margin = (
        125.0
        - industrial_temperature
        - 5.0
    )

    assert_close(
        result["delivery_temperature_margin_K"],
        expected_margin,
    )

    assert (
        result["delivery_temperature_screen_pass"]
        == (expected_margin >= 0.0)
    )

    assert (
        result["preliminary_envelope_pass"]
        == (expected_margin >= 0.0)
    )


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "approach",
    [2.0, 5.0, 6.0, 10.0],
)
def test_configurable_delivery_approach(
    evaluate_case,
    fluid,
    approach,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            delivery_approach_K=approach
        ),
    )

    expected_margin = (
        125.0 - 120.0 - approach
    )

    assert_close(
        result["delivery_temperature_margin_K"],
        expected_margin,
    )

    assert (
        result["delivery_temperature_screen_pass"]
        == (expected_margin >= 0.0)
    )

    assert (
        result["preliminary_envelope_pass"]
        == (expected_margin >= 0.0)
    )


# ============================================================
# MODELLED SUPERHEAT LIMIT
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "maximum_superheat",
    [0.05, 1.0, 5.0, 10.0, 15.0, 20.0, 40.0],
)
def test_modelled_superheat_cap(
    evaluate_case,
    fluid,
    maximum_superheat,
):

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            maximum_superheat_K=maximum_superheat
        ),
    )

    effective_limit = min(
        maximum_superheat,
        15.0,
    )

    assert_close(
        result["effective_maximum_superheat_K"],
        effective_limit,
    )

    assert_close(
        result["superheat_window_K"],
        effective_limit
        - REFERENCE_BOUNDARIES[fluid],
    )

    assert (
        result["preliminary_envelope_pass"]
        == (
            effective_limit
            > REFERENCE_BOUNDARIES[fluid]
        )
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_zero_width_window_rejected(
    evaluate_case,
    baseline_boundary_results,
    fluid,
):

    boundary = baseline_boundary_results[
        fluid
    ]["boundary_superheat_K"]

    result = evaluate_case(
        fluid,
        ThermalEnvelopeDesign(
            maximum_superheat_K=boundary
        ),
    )

    assert_close(
        result["superheat_window_K"],
        0.0,
    )

    assert not result[
        "positive_superheat_window"
    ]

    assert not result[
        "preliminary_envelope_pass"
    ]


# ============================================================
# UNRESOLVED BOUNDARY HANDLING
# ============================================================


@pytest.mark.parametrize(
    "classification",
    [
        "COMPLEX_BOUNDARY_REVIEW",
        "BOUNDARY_ABOVE_SEARCH_DOMAIN",
        "BOUNDARY_LIMIT_REVIEW",
    ],
)
def test_unresolved_boundary_rejected(
    baseline_boundary_results,
    classification,
):

    fluid = "R1233zd(E)"

    boundary_result = dict(
        baseline_boundary_results[fluid]
    )

    boundary_result[
        "boundary_classification"
    ] = classification

    solver = BoundarySolver(fluid)

    try:

        result = evaluate_thermal_envelope(
            BoundaryDesign(fluid=fluid),
            ThermalEnvelopeDesign(),
            boundary_result,
            solver,
        )

        assert not result["boundary_resolved"]

        assert not result[
            "preliminary_envelope_pass"
        ]

    finally:

        solver.clear_cache()


def test_nonmonotonic_boundary_rejected(
    baseline_boundary_results,
):

    fluid = "R1233zd(E)"

    boundary_result = dict(
        baseline_boundary_results[fluid]
    )

    boundary_result[
        "sampled_monotonic_margin"
    ] = False

    solver = BoundarySolver(fluid)

    try:

        result = evaluate_thermal_envelope(
            BoundaryDesign(fluid=fluid),
            ThermalEnvelopeDesign(),
            boundary_result,
            solver,
        )

        assert not result["boundary_resolved"]

        assert not result[
            "preliminary_envelope_pass"
        ]

    finally:

        solver.clear_cache()


# ============================================================
# PUBLIC API CONSISTENCY
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_default_thermal_design_API(
    baseline_envelopes,
    fluid,
):

    result = solve_thermal_envelope(
        BoundaryDesign(fluid=fluid)
    )

    assert result == baseline_envelopes[fluid]


@pytest.mark.parametrize("fluid", FLUIDS)
def test_direct_evaluation_API_consistency(
    evaluate_case,
    fluid,
):

    thermal_design = ThermalEnvelopeDesign(
        source_temperature_C=90.0,
        industrial_temperature_C=115.0,
        source_approach_K=7.0,
        delivery_approach_K=8.0,
        phase_clearance_K=2.0,
        maximum_superheat_K=25.0,
    )

    direct = evaluate_case(
        fluid,
        thermal_design,
    )

    complete = solve_thermal_envelope(
        BoundaryDesign(fluid=fluid),
        thermal_design,
    )

    assert set(direct) == set(complete)

    for field in direct:

        actual = direct[field]

        expected = complete[field]

        if isinstance(actual, float):

            assert_close(
                actual,
                expected,
            )

        else:

            assert actual == expected


def test_custom_design_does_not_change_phase_boundary(
    evaluate_case,
    baseline_thermal_design,
):

    fluid = "R1233zd(E)"

    baseline = evaluate_case(
        fluid,
        baseline_thermal_design,
    )

    modified = evaluate_case(
        fluid,
        replace(
            baseline_thermal_design,
            source_temperature_C=95.0,
            industrial_temperature_C=110.0,
            phase_clearance_K=3.0,
        ),
    )

    assert_close(
        baseline["boundary_superheat_K"],
        modified["boundary_superheat_K"],
    )


# ============================================================
# INVALID THERMAL DESIGN INPUTS
# ============================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {"source_temperature_C": -273.15},
        {"source_temperature_C": -300.0},
        {"source_temperature_C": float("nan")},
        {"source_temperature_C": float("inf")},
        {"source_temperature_C": True},
        {"industrial_temperature_C": -273.15},
        {"industrial_temperature_C": float("nan")},
        {"industrial_temperature_C": float("inf")},
        {"industrial_temperature_C": False},
        {"source_approach_K": 0.0},
        {"source_approach_K": -1.0},
        {"source_approach_K": float("nan")},
        {"source_approach_K": True},
        {"delivery_approach_K": 0.0},
        {"delivery_approach_K": -1.0},
        {"delivery_approach_K": float("inf")},
        {"delivery_approach_K": False},
        {"phase_clearance_K": -0.1},
        {"phase_clearance_K": float("nan")},
        {"phase_clearance_K": float("inf")},
        {"phase_clearance_K": True},
        {"maximum_superheat_K": 0.0},
        {"maximum_superheat_K": -1.0},
        {"maximum_superheat_K": 40.01},
        {"maximum_superheat_K": float("nan")},
        {"maximum_superheat_K": float("inf")},
        {"maximum_superheat_K": True},
    ],
)
def test_invalid_thermal_design(
    overrides,
):

    with pytest.raises((ValueError, TypeError)):

        ThermalEnvelopeDesign(**overrides)


@pytest.mark.parametrize(
    "invalid",
    [None, {}, "R1233zd(E)", 500, True],
)
def test_invalid_boundary_argument(
    invalid,
):

    with pytest.raises(TypeError):

        solve_thermal_envelope(
            invalid,
            ThermalEnvelopeDesign(),
        )


@pytest.mark.parametrize(
    "invalid",
    [{}, "invalid", 500, True],
)
def test_invalid_thermal_argument(
    invalid,
):

    with pytest.raises(TypeError):

        solve_thermal_envelope(
            BoundaryDesign(),
            invalid,
        )

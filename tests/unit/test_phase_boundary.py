"""
Permanent tests for continuous compressor discharge
phase-boundary calculations.

The reference values originate from the verified HP-02
numerical research workflow.

These tests establish numerical reproducibility and
thermodynamic consistency, not experimental validation.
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
def baseline_design():

    return BoundaryDesign()


@pytest.fixture(scope="module")
def baseline_boundaries():

    return {
        fluid: solve_phase_boundary(
            BoundaryDesign(fluid=fluid)
        )
        for fluid in FLUIDS
    }


# ============================================================
# DESIGN CONTRACT
# ============================================================


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("fluid", "R1233zd(E)"),
        ("evaporation_temperature_C", 60.0),
        ("condensation_temperature_C", 125.0),
        ("compressor_isentropic_efficiency", 0.75),
    ],
)
def test_default_boundary_design(
    baseline_design,
    field,
    expected,
):

    assert getattr(
        baseline_design,
        field,
    ) == expected


def test_boundary_design_is_immutable(
    baseline_design,
):

    with pytest.raises(FrozenInstanceError):

        baseline_design.fluid = "R245fa"


# ============================================================
# BASELINE NUMERICAL REGRESSION
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_phase_boundary(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert_close(
        result["boundary_superheat_K"],
        REFERENCE_BOUNDARIES[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_boundary_classification(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert (
        result["boundary_classification"]
        == "BOUNDARY_RESOLVED"
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_boundary_monotonicity(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert result["sampled_monotonic_margin"]

    assert (
        result["minimum_sampled_increment_J_kg"]
        >= -0.001
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_boundary_root_count(
    baseline_boundaries,
    fluid,
):

    assert (
        baseline_boundaries[fluid][
            "detected_root_count"
        ] == 1
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_boundary_residual(
    baseline_boundaries,
    fluid,
):

    residual = baseline_boundaries[fluid][
        "root_residual_J_kg"
    ]

    assert math.isfinite(residual)

    assert abs(residual) < 1e-4


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_search_domain_signs(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert result["margin_at_zero_SH_J_kg"] < 0.0

    assert result["margin_at_40K_SH_J_kg"] > 0.0


@pytest.mark.parametrize("fluid", FLUIDS)
def test_boundary_probe_signs(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert result["below_boundary_margin_J_kg"] < 0.0

    assert result["above_boundary_margin_J_kg"] > 0.0


@pytest.mark.parametrize("fluid", FLUIDS)
def test_boundary_probe_phases(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert not result[
        "below_boundary_vapour_endpoint"
    ]

    assert result[
        "above_boundary_vapour_endpoint"
    ]


def test_reference_boundary_order(
    baseline_boundaries,
):

    reference = baseline_boundaries[
        "R1233zd(E)"
    ]["boundary_superheat_K"]

    benchmark = baseline_boundaries[
        "R245fa"
    ]["boundary_superheat_K"]

    alternative = baseline_boundaries[
        "R1336mzz(Z)"
    ]["boundary_superheat_K"]

    assert reference < benchmark < alternative


def test_boundary_result_schema(
    baseline_boundaries,
):

    expected = {
        "boundary_classification",
        "boundary_superheat_K",
        "sampled_monotonic_margin",
        "detected_root_count",
        "margin_at_zero_SH_J_kg",
        "margin_at_40K_SH_J_kg",
        "minimum_sampled_increment_J_kg",
        "root_residual_J_kg",
        "below_boundary_margin_J_kg",
        "above_boundary_margin_J_kg",
        "below_boundary_vapour_endpoint",
        "above_boundary_vapour_endpoint",
        "source_maximum_superheat_K",
        "source_superheat_headroom_K",
        "source_limit_margin_J_kg",
        "source_limit_vapour_endpoint",
        "sink_temperature_screen_pass",
        "source_sink_vapour_screen_pass",
    }

    assert set(
        baseline_boundaries["R1233zd(E)"]
    ) == expected


# ============================================================
# DIRECT PHASE AND ENTHALPY VERIFICATION
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_direct_boundary_margin(
    baseline_boundaries,
    fluid,
):

    solver = BoundarySolver(fluid)

    try:

        boundary = baseline_boundaries[
            fluid
        ]["boundary_superheat_K"]

        margin = solver.margin(
            333.15,
            398.15,
            0.75,
            boundary,
        )

        assert math.isfinite(margin)

        assert abs(margin) < 1e-4

    finally:

        solver.clear_cache()


@pytest.mark.parametrize("fluid", FLUIDS)
def test_direct_phase_transition(
    baseline_boundaries,
    fluid,
):

    solver = BoundarySolver(fluid)

    try:

        boundary = baseline_boundaries[
            fluid
        ]["boundary_superheat_K"]

        below = solver.flash(
            333.15,
            398.15,
            0.75,
            boundary - 0.05,
        )

        above = solver.flash(
            333.15,
            398.15,
            0.75,
            boundary + 0.05,
        )

        assert not below["vapour_endpoint"]

        assert above["vapour_endpoint"]

        assert below["flash_margin_J_kg"] < 0.0

        assert above["flash_margin_J_kg"] > 0.0

    finally:

        solver.clear_cache()


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize(
    "superheat",
    [5.0, 10.0, 15.0, 20.0],
)
def test_discrete_phase_boundary_consistency(
    baseline_boundaries,
    fluid,
    superheat,
):

    solver = BoundarySolver(fluid)

    try:

        boundary = baseline_boundaries[
            fluid
        ]["boundary_superheat_K"]

        margin = solver.margin(
            333.15,
            398.15,
            0.75,
            superheat,
        )

        flash = solver.flash(
            333.15,
            398.15,
            0.75,
            superheat,
        )

        expected_vapour = (
            superheat > boundary
        )

        assert (
            flash["vapour_endpoint"]
            == expected_vapour
        )

        assert (
            margin > 0.0
        ) == expected_vapour

        assert math.isfinite(
            flash["flash_enthalpy_residual_J_kg"]
        )

    finally:

        solver.clear_cache()


# ============================================================
# REFERENCE SOURCE-SINK ENVELOPE
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_source_maximum_superheat(
    baseline_boundaries,
    fluid,
):

    assert_close(
        baseline_boundaries[fluid][
            "source_maximum_superheat_K"
        ],
        15.0,
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_source_superheat_headroom(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert_close(
        result["source_superheat_headroom_K"],
        15.0 - REFERENCE_BOUNDARIES[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_source_limit_vapour(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert result["source_limit_vapour_endpoint"]

    assert result["source_limit_margin_J_kg"] > 0.0


@pytest.mark.parametrize("fluid", FLUIDS)
def test_reference_source_sink_screen(
    baseline_boundaries,
    fluid,
):

    result = baseline_boundaries[fluid]

    assert result["sink_temperature_screen_pass"]

    assert result["source_sink_vapour_screen_pass"]


@pytest.mark.parametrize("fluid", FLUIDS)
def test_insufficient_delivery_temperature(
    fluid,
):

    result = solve_phase_boundary(
        BoundaryDesign(
            fluid=fluid,
            condensation_temperature_C=120.0,
        )
    )

    assert not result[
        "sink_temperature_screen_pass"
    ]

    assert not result[
        "source_sink_vapour_screen_pass"
    ]


# ============================================================
# ZERO-SUPERHEAT BOUNDARY
# ============================================================


@pytest.mark.parametrize(
    "fluid",
    ["R1233zd(E)", "R245fa"],
)
def test_zero_boundary_search(fluid):

    candidates = [
        (40.0, 150.0, 0.60),
        (50.0, 140.0, 0.60),
        (60.0, 125.0, 0.60),
        (40.0, 125.0, 0.60),
    ]

    zero_boundary = None

    for te, tc, efficiency in candidates:

        result = solve_phase_boundary(
            BoundaryDesign(
                fluid=fluid,
                evaporation_temperature_C=te,
                condensation_temperature_C=tc,
                compressor_isentropic_efficiency=efficiency,
            )
        )

        if (
            result["boundary_classification"]
            == "VAPOUR_AT_ZERO_SUPERHEAT"
        ):

            zero_boundary = result

            break

    assert zero_boundary is not None

    assert_close(
        zero_boundary["boundary_superheat_K"],
        0.0,
    )

    assert (
        zero_boundary["detected_root_count"]
        == 0
    )


# ============================================================
# INVALID INPUTS
# ============================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {"fluid": "UnsupportedFluid"},
        {"fluid": None},
        {"evaporation_temperature_C": float("nan")},
        {"evaporation_temperature_C": float("inf")},
        {"evaporation_temperature_C": True},
        {"evaporation_temperature_C": -273.15},
        {"evaporation_temperature_C": -250.0},
        {"evaporation_temperature_C": 125.0},
        {"evaporation_temperature_C": 130.0},
        {"condensation_temperature_C": float("nan")},
        {"condensation_temperature_C": float("inf")},
        {"condensation_temperature_C": 180.0},
        {"condensation_temperature_C": 50.0},
        {"compressor_isentropic_efficiency": 0.0},
        {"compressor_isentropic_efficiency": -0.1},
        {"compressor_isentropic_efficiency": 1.01},
        {"compressor_isentropic_efficiency": True},
        {"compressor_isentropic_efficiency": float("nan")},
        {"compressor_isentropic_efficiency": float("inf")},
    ],
)
def test_invalid_boundary_design(overrides):

    with pytest.raises((ValueError, TypeError)):

        BoundaryDesign(**overrides)


@pytest.mark.parametrize(
    "invalid",
    [None, {}, "R1233zd(E)", 500, True],
)
def test_invalid_boundary_solver_argument(
    invalid,
):

    with pytest.raises(TypeError):

        solve_phase_boundary(invalid)


# ============================================================
# DETERMINISTIC REPRODUCIBILITY
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_repeated_boundary_calculation(
    baseline_design,
    baseline_boundaries,
    fluid,
):

    result = solve_phase_boundary(
        replace(
            baseline_design,
            fluid=fluid,
        )
    )

    expected = baseline_boundaries[fluid]

    assert set(result) == set(expected)

    for field in result:

        actual_value = result[field]

        expected_value = expected[field]

        if isinstance(actual_value, float):

            assert_close(
                actual_value,
                expected_value,
            )

        else:

            assert actual_value == expected_value

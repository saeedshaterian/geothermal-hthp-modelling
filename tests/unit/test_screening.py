"""Regression tests for integrated thermal and phase screening."""

from copy import deepcopy

import pytest

from geothermal_hthp.heat_pumps.screening import screen_cycle
from geothermal_hthp.heat_pumps.thermal_envelope import (
    ThermalEnvelopeDesign,
)


FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)


def make_row(**changes):
    """Build a controlled synthetic cycle record."""

    row = {
        "fluid": "R1233zd(E)",
        "source_temperature_C": 80.0,
        "industrial_temperature_C": 120.0,
        "evaporation_temperature_C": 60.0,
        "condensation_temperature_C": 125.0,
        "compressor_isentropic_efficiency": 0.75,
        "superheat_K": 10.0,
        "subcooling_K": 5.0,
        "calculation_status": "COMPLETED",
        "cycle_valid": True,
        "actual_vapour_endpoint": True,
    }

    row.update(changes)

    return row


def make_boundary(**changes):
    """Build a controlled phase-boundary test fixture."""

    result = {
        "boundary_classification": "BOUNDARY_RESOLVED",
        "boundary_superheat_K": 2.0,
        "sampled_monotonic_margin": True,
    }

    result.update(changes)

    return result


def evaluate(row=None, design=None, boundary=None):
    """Evaluate screening with controlled boundary data."""

    if row is None:
        row = make_row()

    if boundary is None:
        boundary = make_boundary()

    return screen_cycle(
        row,
        thermal_design=design,
        boundary_result=boundary,
    )


def test_default_screening():
    result = evaluate()

    assert result["integrated_screen_pass"] is True
    assert result["legacy_thermal_phase_screen_pass"] is True
    assert result["source_temperature_margin_K"] == 5.0
    assert result["delivery_temperature_margin_K"] == 0.0
    assert result["operating_phase_clearance_K"] == 8.0


def test_default_approaches():
    result = evaluate()

    assert result["screen_source_approach_K"] == 5.0
    assert result["screen_delivery_approach_K"] == 5.0


@pytest.mark.parametrize(
    "approach",
    [1.0, 2.5, 5.0, 7.5, 10.0, 10.01, 12.0, 15.0],
)
def test_implicit_source_approach(approach):
    row = make_row(source_approach_K=approach)

    result = evaluate(row)

    expected_margin = 80.0 - 60.0 - 10.0 - approach

    assert result["screen_source_approach_K"] == approach

    assert result["source_temperature_margin_K"] == (
        pytest.approx(expected_margin)
    )

    assert result["source_temperature_screen_pass"] is (
        expected_margin >= 0.0
    )

    assert result["integrated_screen_pass"] is (
        expected_margin >= 0.0
    )


@pytest.mark.parametrize(
    "approach",
    [1.0, 2.5, 4.99, 5.0, 5.01, 7.5, 10.0, 15.0],
)
def test_implicit_delivery_approach(approach):
    row = make_row(delivery_approach_K=approach)

    result = evaluate(row)

    expected_margin = 125.0 - 120.0 - approach

    assert result["screen_delivery_approach_K"] == approach

    assert result["delivery_temperature_margin_K"] == (
        pytest.approx(expected_margin)
    )

    assert result["delivery_temperature_screen_pass"] is (
        expected_margin >= 0.0
    )

    assert result["integrated_screen_pass"] is (
        expected_margin >= 0.0
    )


@pytest.mark.parametrize("source", [2.0, 5.0, 10.0, 12.0])
@pytest.mark.parametrize("delivery", [2.0, 5.0, 7.0, 10.0])
def test_combined_implicit_configuration(source, delivery):
    row = make_row(
        source_approach_K=source,
        delivery_approach_K=delivery,
    )

    result = evaluate(row)

    expected = source <= 10.0 and delivery <= 5.0

    assert result["screen_source_approach_K"] == source
    assert result["screen_delivery_approach_K"] == delivery
    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize("source", [2.0, 5.0, 10.0, 15.0])
@pytest.mark.parametrize("delivery", [2.0, 5.0, 8.0])
def test_explicit_and_implicit_agreement(source, delivery):
    row = make_row(
        source_approach_K=source,
        delivery_approach_K=delivery,
    )

    design = ThermalEnvelopeDesign(
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        source_approach_K=source,
        delivery_approach_K=delivery,
    )

    implicit = evaluate(row)
    explicit = evaluate(row, design)

    assert implicit == explicit


def test_explicit_design_has_priority():
    row = make_row(
        source_approach_K=20.0,
        delivery_approach_K=20.0,
    )

    design = ThermalEnvelopeDesign(
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        source_approach_K=5.0,
        delivery_approach_K=5.0,
    )

    implicit = evaluate(row)
    explicit = evaluate(row, design)

    assert implicit["integrated_screen_pass"] is False
    assert explicit["integrated_screen_pass"] is True


@pytest.mark.parametrize(
    "source,delivery",
    [
        ("5", "5"),
        ("10.0", "5.0"),
        ("12", "3"),
        ("2.5", "7.5"),
    ],
)
def test_csv_numeric_approaches(source, delivery):
    row = make_row(
        source_approach_K=source,
        delivery_approach_K=delivery,
    )

    result = evaluate(row)

    assert result["screen_source_approach_K"] == float(source)
    assert result["screen_delivery_approach_K"] == float(delivery)


@pytest.mark.parametrize(
    "field",
    [
        "source_approach_K",
        "delivery_approach_K",
    ],
)
@pytest.mark.parametrize(
    "invalid",
    [
        0.0,
        -1.0,
        float("nan"),
        float("inf"),
        float("-inf"),
        True,
        False,
        None,
        "invalid",
        "",
    ],
)
def test_invalid_implicit_approach(field, invalid):
    row = make_row(**{field: invalid})

    with pytest.raises((TypeError, ValueError)):
        evaluate(row)


@pytest.mark.parametrize(
    "temperature,expected",
    [
        (60.0, False),
        (70.0, False),
        (74.99, False),
        (75.0, True),
        (75.01, True),
        (80.0, True),
        (100.0, True),
    ],
)
def test_source_temperature_threshold(temperature, expected):
    row = make_row(source_temperature_C=temperature)

    result = evaluate(row)

    assert result["source_temperature_screen_pass"] is expected
    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize(
    "temperature,expected",
    [
        (100.0, True),
        (115.0, True),
        (119.99, True),
        (120.0, True),
        (120.01, False),
        (125.0, False),
        (130.0, False),
    ],
)
def test_delivery_temperature_threshold(temperature, expected):
    row = make_row(industrial_temperature_C=temperature)

    result = evaluate(row)

    assert result["delivery_temperature_screen_pass"] is expected
    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize(
    "threshold,expected",
    [
        (0.0, True),
        (1.0, True),
        (5.0, True),
        (9.99, True),
        (10.0, False),
        (10.01, False),
        (15.0, False),
    ],
)
def test_strict_phase_boundary(threshold, expected):
    boundary = make_boundary(
        boundary_superheat_K=threshold,
    )

    result = evaluate(boundary=boundary)

    assert result["operating_phase_clearance_K"] == (
        pytest.approx(10.0 - threshold)
    )

    assert result["operating_phase_clearance_pass"] is expected
    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize(
    "clearance,expected",
    [
        (0.0, True),
        (1.0, True),
        (5.0, True),
        (7.99, True),
        (8.0, True),
        (8.01, False),
        (10.0, False),
    ],
)
def test_required_phase_clearance(clearance, expected):
    design = ThermalEnvelopeDesign(
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        phase_clearance_K=clearance,
    )

    result = evaluate(design=design)

    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize(
    "threshold",
    [None, "", -1.0, float("nan"), float("inf")],
)
def test_unresolved_boundary_threshold(threshold):
    boundary = make_boundary(
        boundary_superheat_K=threshold,
    )

    result = evaluate(boundary=boundary)

    assert result["screen_boundary_resolved"] is False
    assert result["integrated_screen_pass"] is False


@pytest.mark.parametrize(
    "classification",
    ["UNKNOWN", "UNRESOLVED", "FAILED"],
)
def test_unresolved_boundary_classification(classification):
    boundary = make_boundary(
        boundary_classification=classification,
    )

    result = evaluate(boundary=boundary)

    assert result["screen_boundary_resolved"] is False
    assert result["integrated_screen_pass"] is False


def test_nonmonotonic_boundary_rejected():
    boundary = make_boundary(
        sampled_monotonic_margin=False,
    )

    result = evaluate(boundary=boundary)

    assert result["screen_boundary_resolved"] is False
    assert result["integrated_screen_pass"] is False


def test_zero_superheat_boundary():
    boundary = make_boundary(
        boundary_classification="VAPOUR_AT_ZERO_SUPERHEAT",
        boundary_superheat_K=0.0,
    )

    result = evaluate(boundary=boundary)

    assert result["screen_boundary_resolved"] is True
    assert result["integrated_screen_pass"] is True


@pytest.mark.parametrize(
    "cap,expected",
    [
        (1.0, False),
        (5.0, False),
        (9.99, False),
        (10.0, True),
        (15.0, True),
        (40.0, True),
    ],
)
def test_superheat_cap(cap, expected):
    design = ThermalEnvelopeDesign(
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        maximum_superheat_K=cap,
    )

    result = evaluate(design=design)

    assert result["modelled_superheat_range_pass"] is expected
    assert result["integrated_screen_pass"] is expected


@pytest.mark.parametrize(
    "value",
    [False, "False", "false", "0"],
)
def test_invalid_cycle_boolean_representations(value):
    row = make_row(cycle_valid=value)

    result = evaluate(row)

    assert result["legacy_thermal_phase_screen_pass"] is False
    assert result["integrated_screen_pass"] is False


@pytest.mark.parametrize(
    "value",
    [False, "False", "false", "0"],
)
def test_non_vapour_boolean_representations(value):
    row = make_row(actual_vapour_endpoint=value)

    result = evaluate(row)

    assert result["integrated_screen_pass"] is False


@pytest.mark.parametrize(
    "field",
    ["cycle_valid", "actual_vapour_endpoint"],
)
def test_invalid_boolean_string(field):
    row = make_row(**{field: "INVALID_BOOLEAN"})

    with pytest.raises((TypeError, ValueError)):
        evaluate(row)


@pytest.mark.parametrize(
    "status",
    ["FAILED", "PENDING", "NOT_COMPLETED", ""],
)
def test_incomplete_calculation(status):
    row = make_row(calculation_status=status)

    result = evaluate(row)

    assert result["legacy_thermal_phase_screen_pass"] is False
    assert result["integrated_screen_pass"] is False
    assert result["screen_boundary_resolved"] is False


@pytest.mark.parametrize(
    "field",
    [
        "evaporation_temperature_C",
        "condensation_temperature_C",
        "superheat_K",
        "compressor_isentropic_efficiency",
    ],
)
@pytest.mark.parametrize(
    "invalid",
    [float("nan"), float("inf"), float("-inf")],
)
def test_nonfinite_operating_parameters(field, invalid):
    row = make_row(**{field: invalid})

    with pytest.raises(ValueError):
        evaluate(row)


@pytest.mark.parametrize(
    "invalid",
    [None, 42, "cycle", [], (), True],
)
def test_invalid_cycle_input_type(invalid):
    with pytest.raises(TypeError):
        screen_cycle(invalid)


@pytest.mark.parametrize(
    "invalid",
    [42, "design", {}, [], True],
)
def test_invalid_thermal_design_type(invalid):
    with pytest.raises(TypeError):
        screen_cycle(
            make_row(),
            thermal_design=invalid,
        )


def test_cycle_record_is_not_modified():
    row = make_row(
        source_approach_K=7.0,
        delivery_approach_K=4.0,
    )

    original = deepcopy(row)

    evaluate(row)

    assert row == original


def test_boundary_record_is_not_modified():
    boundary = make_boundary()
    original = deepcopy(boundary)

    evaluate(boundary=boundary)

    assert boundary == original


def test_screening_is_deterministic():
    row = make_row()
    boundary = make_boundary()

    first = evaluate(row, boundary=boundary)
    second = evaluate(row, boundary=boundary)

    assert first == second


def test_source_approach_monotonicity():
    decisions = []

    for approach in (1.0, 5.0, 10.0, 12.0, 15.0):
        result = evaluate(
            make_row(source_approach_K=approach)
        )

        decisions.append(result["integrated_screen_pass"])

    assert decisions == [True, True, True, False, False]


def test_delivery_approach_monotonicity():
    decisions = []

    for approach in (1.0, 3.0, 5.0, 7.0, 10.0):
        result = evaluate(
            make_row(delivery_approach_K=approach)
        )

        decisions.append(result["integrated_screen_pass"])

    assert decisions == [True, True, True, False, False]


def test_phase_clearance_monotonicity():
    decisions = []

    for clearance in (0.0, 1.0, 5.0, 8.0, 9.0, 12.0):
        design = ThermalEnvelopeDesign(
            source_temperature_C=80.0,
            industrial_temperature_C=120.0,
            phase_clearance_K=clearance,
        )

        result = evaluate(design=design)

        decisions.append(result["integrated_screen_pass"])

    assert decisions == [True, True, True, True, False, False]


@pytest.mark.parametrize(
    "fluid,threshold",
    [
        ("R1233zd(E)", 0.1044134864),
        ("R1336mzz(Z)", 13.4258074771),
        ("R245fa", 2.3876997628),
    ],
)
def test_real_public_boundary_solver(fluid, threshold):
    row = make_row(
        fluid=fluid,
        superheat_K=15.0,
    )

    result = screen_cycle(row)

    assert result["screen_boundary_resolved"] is True

    assert result["screen_boundary_superheat_K"] == (
        pytest.approx(threshold, abs=1e-6, rel=0.0)
    )

    assert result["operating_phase_clearance_K"] == (
        pytest.approx(15.0 - threshold, abs=1e-6, rel=0.0)
    )

    assert result["integrated_screen_pass"] is True


@pytest.mark.parametrize("fluid", FLUIDS)
def test_invalid_cycle_skips_boundary_solver(fluid):
    row = make_row(
        fluid=fluid,
        cycle_valid=False,
    )

    result = screen_cycle(row)

    assert result["screen_boundary_resolved"] is False
    assert result["screen_boundary_classification"] == (
        "NOT_EVALUATED"
    )
    assert result["integrated_screen_pass"] is False


def test_legacy_and_integrated_screen_distinction():
    design = ThermalEnvelopeDesign(
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        phase_clearance_K=9.0,
    )

    result = evaluate(design=design)

    assert result["legacy_thermal_phase_screen_pass"] is True
    assert result["operating_phase_clearance_pass"] is False
    assert result["integrated_screen_pass"] is False
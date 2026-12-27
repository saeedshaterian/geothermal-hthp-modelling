"""Streaming and phase-boundary cache regression tests."""

from copy import deepcopy
from unittest.mock import patch

import pytest

from geothermal_hthp.heat_pumps import screening
from geothermal_hthp.heat_pumps.thermal_envelope import (
    ThermalEnvelopeDesign,
)


FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)


def make_row(**changes):
    """Create a controlled cycle record."""

    row = {
        "scenario_id": "TEST-001",
        "fluid": "R1233zd(E)",
        "source_temperature_C": 80.0,
        "industrial_temperature_C": 120.0,
        "evaporation_temperature_C": 60.0,
        "condensation_temperature_C": 125.0,
        "compressor_isentropic_efficiency": 0.75,
        "superheat_K": 10.0,
        "subcooling_K": 5.0,
        "source_approach_K": 5.0,
        "delivery_approach_K": 5.0,
        "calculation_status": "COMPLETED",
        "cycle_valid": True,
        "actual_vapour_endpoint": True,
    }

    row.update(changes)

    return row


def make_boundary():
    """Create a synthetic resolved boundary."""

    return {
        "boundary_classification": "BOUNDARY_RESOLVED",
        "boundary_superheat_K": 2.0,
        "sampled_monotonic_margin": True,
    }


def stream(rows, design=None):
    return list(
        screening.iter_screened_results(
            rows,
            thermal_design=design,
        )
    )


def test_empty_stream():
    assert stream([]) == []


def test_empty_generator():
    assert stream(iter(())) == []


def test_single_record():
    row = make_row()

    result = stream([row])

    assert len(result) == 1
    assert result[0]["integrated_screen_pass"] is True


@pytest.mark.parametrize("count", [1, 2, 5, 10, 25, 100])
def test_stream_record_count(count):
    rows = [
        make_row(scenario_id=f"TEST-{index}")
        for index in range(count)
    ]

    results = stream(rows)

    assert len(results) == count


@pytest.mark.parametrize("count", [2, 5, 10, 25])
def test_stream_preserves_order(count):
    rows = [
        make_row(scenario_id=f"TEST-{index}")
        for index in range(count)
    ]

    results = stream(rows)

    assert [
        result["scenario_id"]
        for result in results
    ] == [
        row["scenario_id"]
        for row in rows
    ]


def test_stream_preserves_original_records():
    rows = [
        make_row(superheat_K=5.0),
        make_row(superheat_K=10.0),
        make_row(superheat_K=15.0),
    ]

    original = deepcopy(rows)

    stream(rows)

    assert rows == original


def test_stream_preserves_extra_metadata():
    row = make_row(
        experiment_id="EXP-001",
        source_identifier="CONTROL",
    )

    result = stream([row])[0]

    assert result["experiment_id"] == "EXP-001"
    assert result["source_identifier"] == "CONTROL"


def test_iterator_is_lazy():
    consumed = []

    def records():
        for index in range(5):
            consumed.append(index)
            yield make_row(scenario_id=str(index))

    iterator = screening.iter_screened_results(records())

    assert consumed == []

    first = next(iterator)

    assert consumed == [0]
    assert first["scenario_id"] == "0"


def test_iterator_accepts_generator():
    rows = (
        make_row(scenario_id=str(index))
        for index in range(10)
    )

    results = stream(rows)

    assert len(results) == 10


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("superheat", [5.0, 10.0, 15.0])
def test_stream_direct_api_agreement(fluid, superheat):
    row = make_row(
        fluid=fluid,
        superheat_K=superheat,
    )

    direct = screening.screen_cycle(row)

    streamed = stream([row])[0]

    for key, value in direct.items():
        assert streamed[key] == value


@pytest.mark.parametrize("fluid", FLUIDS)
def test_stream_real_boundary_reproduction(fluid):
    thresholds = {
        "R1233zd(E)": 0.1044134864,
        "R1336mzz(Z)": 13.4258074771,
        "R245fa": 2.3876997628,
    }

    row = make_row(
        fluid=fluid,
        superheat_K=15.0,
    )

    result = stream([row])[0]

    assert result["screen_boundary_superheat_K"] == (
        pytest.approx(
            thresholds[fluid],
            abs=1e-6,
            rel=0.0,
        )
    )

    assert result["screen_boundary_resolved"] is True


@pytest.mark.parametrize("count", [2, 5, 10, 100])
def test_repeated_boundary_computed_once(count):
    rows = [
        make_row(scenario_id=str(index))
        for index in range(count)
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert len(results) == count
    assert solver.call_count == 1


@pytest.mark.parametrize(
    "field,values",
    [
        ("superheat_K", [5.0, 10.0, 15.0, 20.0]),
        ("subcooling_K", [0.0, 5.0, 10.0, 15.0]),
        ("source_temperature_C", [70.0, 80.0, 90.0]),
        ("industrial_temperature_C", [110.0, 120.0, 125.0]),
        ("source_approach_K", [2.0, 5.0, 10.0]),
        ("delivery_approach_K", [2.0, 5.0, 10.0]),
    ],
)
def test_nonboundary_parameters_reuse_cache(field, values):
    rows = [
        make_row(**{field: value})
        for value in values
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert len(results) == len(values)
    assert solver.call_count == 1


@pytest.mark.parametrize(
    "field,values",
    [
        ("fluid", list(FLUIDS)),
        ("evaporation_temperature_C", [50.0, 60.0, 70.0]),
        ("condensation_temperature_C", [120.0, 125.0, 130.0]),
        ("compressor_isentropic_efficiency", [0.6, 0.75, 0.9]),
    ],
)
def test_boundary_parameters_create_distinct_cache_keys(
    field,
    values,
):
    rows = [
        make_row(**{field: value})
        for value in values
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert len(results) == len(values)
    assert solver.call_count == len(values)


def test_nonconsecutive_cache_reuse():
    rows = [
        make_row(evaporation_temperature_C=60.0),
        make_row(evaporation_temperature_C=65.0),
        make_row(evaporation_temperature_C=60.0),
        make_row(evaporation_temperature_C=65.0),
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert len(results) == 4
    assert solver.call_count == 2


def test_cache_is_local_to_iterator():
    rows = [make_row()]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        stream(rows)
        stream(rows)

    assert solver.call_count == 2


@pytest.mark.parametrize(
    "status",
    ["FAILED", "PENDING", "NOT_COMPLETED"],
)
def test_incomplete_records_skip_solver(status):
    row = make_row(calculation_status=status)

    with patch.object(
        screening,
        "solve_phase_boundary",
    ) as solver:
        result = stream([row])[0]

    solver.assert_not_called()

    assert result["integrated_screen_pass"] is False
    assert result["screen_boundary_resolved"] is False


@pytest.mark.parametrize(
    "value",
    [False, "False", "false", "0"],
)
def test_invalid_cycles_skip_solver(value):
    row = make_row(cycle_valid=value)

    with patch.object(
        screening,
        "solve_phase_boundary",
    ) as solver:
        result = stream([row])[0]

    solver.assert_not_called()

    assert result["integrated_screen_pass"] is False


def test_mixed_valid_and_invalid_stream():
    rows = [
        make_row(),
        make_row(cycle_valid=False),
        make_row(calculation_status="FAILED"),
        make_row(),
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert solver.call_count == 1

    assert [
        item["integrated_screen_pass"]
        for item in results
    ] == [True, False, False, True]


@pytest.mark.parametrize(
    "source,delivery,expected",
    [
        (5.0, 5.0, True),
        (10.0, 5.0, True),
        (10.01, 5.0, False),
        (5.0, 5.01, False),
        (2.0, 2.0, True),
        (15.0, 10.0, False),
    ],
)
def test_stream_implicit_configuration(source, delivery, expected):
    row = make_row(
        source_approach_K=source,
        delivery_approach_K=delivery,
    )

    result = stream([row])[0]

    assert result["screen_source_approach_K"] == source
    assert result["screen_delivery_approach_K"] == delivery
    assert result["integrated_screen_pass"] is expected


def test_stream_explicit_configuration_priority():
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

    implicit = stream([row])[0]
    explicit = stream([row], design)[0]

    assert implicit["integrated_screen_pass"] is False
    assert explicit["integrated_screen_pass"] is True


def test_cache_does_not_override_thermal_configuration():
    rows = [
        make_row(source_approach_K=5.0),
        make_row(source_approach_K=15.0),
        make_row(delivery_approach_K=10.0),
    ]

    with patch.object(
        screening,
        "solve_phase_boundary",
        return_value=make_boundary(),
    ) as solver:
        results = stream(rows)

    assert solver.call_count == 1

    assert [
        result["integrated_screen_pass"]
        for result in results
    ] == [True, False, False]


def test_stream_solver_exception_propagates():
    with patch.object(
        screening,
        "solve_phase_boundary",
        side_effect=RuntimeError("Controlled solver failure"),
    ):
        with pytest.raises(
            RuntimeError,
            match="Controlled solver failure",
        ):
            stream([make_row()])


def test_stream_no_equipment_validation_claim():
    result = stream([make_row()])[0]

    assert result["heat_exchanger_feasibility_verified"] is False

    assert result["compressor_operating_limits_verified"] is False
"""
Permanent tests for multi-refrigerant batch calculations.

The tests verify direct cycle API equivalence, reference
environment temperature propagation, operating-domain
rejection, deterministic output and CSV precision.

The full historical thermodynamic regression is maintained
separately from these lightweight automated tests.
"""

from __future__ import annotations

import csv
import math

from collections import Counter
from dataclasses import replace
from itertools import islice

import pytest

from geothermal_hthp.heat_pumps.cycle import (
    CycleDesign,
    solve_cycle,
)

from geothermal_hthp.heat_pumps.parametric_grid import (
    ParametricGridDesign,
    generate_grid,
    scenario_key,
)

from geothermal_hthp.heat_pumps.batch_solver import (
    RESULT_FIELDS,
    iter_batch_results,
    solve_batch,
    write_batch_csv,
)


FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

REL_TOL = 1e-8
ABS_TOL = 1e-7

BASELINE_COP = {
    "R1233zd(E)": 3.414939031922924,
    "R1336mzz(Z)": 3.267491334719075,
    "R245fa": 3.2055508229246774,
}

BASELINE_VALIDITY = {
    "R1233zd(E)": True,
    "R1336mzz(Z)": False,
    "R245fa": True,
}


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


def assert_equal_value(actual, expected):

    if isinstance(expected, bool):

        assert actual == expected

    elif isinstance(expected, float):

        if math.isnan(expected):

            assert math.isnan(actual)

        else:

            assert_close(actual, expected)

    else:

        assert actual == expected


def assert_records_equal(actual, expected):

    assert set(actual) == set(expected)

    for field in expected:

        assert_equal_value(
            actual[field],
            expected[field],
        )


def make_design(**overrides):

    parameters = {
        "fluids": FLUIDS,
        "evaporation_temperatures_C": (60.0,),
        "condensation_temperatures_C": (125.0,),
        "compressor_efficiencies": (0.75,),
        "superheat_values_K": (10.0,),
        "subcooling_values_K": (5.0,),
    }

    parameters.update(overrides)

    return ParametricGridDesign(**parameters)


def cycle_design_from_record(row):

    return CycleDesign(
        fluid=row["fluid"],
        evaporation_temperature_C=row[
            "evaporation_temperature_C"
        ],
        condensation_temperature_C=row[
            "condensation_temperature_C"
        ],
        compressor_isentropic_efficiency=row[
            "compressor_isentropic_efficiency"
        ],
        superheat_K=row["superheat_K"],
        subcooling_K=row["subcooling_K"],
        source_temperature_C=row[
            "source_temperature_C"
        ],
        industrial_temperature_C=row[
            "industrial_temperature_C"
        ],
        motor_efficiency=row["motor_efficiency"],
        heating_capacity_kW=row["heating_capacity_kW"],
        reference_environment_temperature_K=row[
            "reference_temperature_K"
        ],
    )


@pytest.fixture(scope="module")
def baseline_design():

    return make_design()


@pytest.fixture(scope="module")
def baseline_results(baseline_design):

    return {
        row["fluid"]: row
        for row in solve_batch(baseline_design)
    }


@pytest.fixture(scope="module")
def small_design():

    return make_design(
        evaporation_temperatures_C=(54.0, 60.0),
        condensation_temperatures_C=(125.0, 130.0),
        compressor_efficiencies=(0.75, 0.85),
        superheat_values_K=(10.0, 20.0),
        subcooling_values_K=(0.0, 5.0),
    )


@pytest.fixture(scope="module")
def small_results(small_design):

    return solve_batch(small_design)


# ============================================================
# BATCH CONTRACT
# ============================================================


def test_baseline_result_count(baseline_results):

    assert len(baseline_results) == 3

    assert set(baseline_results) == set(FLUIDS)


def test_batch_result_count(
    small_design,
    small_results,
):

    assert small_design.scenario_count == 96

    assert len(small_results) == 96


def test_batch_result_fields(
    baseline_design,
    baseline_results,
):

    input_fields = set(
        generate_grid(baseline_design)[0]
    )

    assert len(RESULT_FIELDS) == 41

    assert not (
        input_fields & set(RESULT_FIELDS)
    )

    expected = (
        input_fields | set(RESULT_FIELDS)
    )

    for row in baseline_results.values():

        assert set(row) == expected

        assert len(row) == 66


def test_original_scenario_fields_preserved(
    small_design,
    small_results,
):

    original = generate_grid(small_design)

    for source, result in zip(
        original,
        small_results,
        strict=True,
    ):

        for field in source:

            assert_equal_value(
                result[field],
                source[field],
            )


def test_scenario_identifiers_unique(small_results):

    identifiers = [
        row["scenario_id"]
        for row in small_results
    ]

    assert len(identifiers) == len(set(identifiers))


def test_scenario_keys_unique(small_results):

    keys = [
        scenario_key(row)
        for row in small_results
    ]

    assert len(keys) == len(set(keys))


def test_fluid_counts(small_results):

    counts = Counter(
        row["fluid"]
        for row in small_results
    )

    assert counts == {
        fluid: 32
        for fluid in FLUIDS
    }


def test_iterator_list_equivalence(
    small_design,
    small_results,
):

    actual = list(
        iter_batch_results(small_design)
    )

    assert len(actual) == len(small_results)

    for left, right in zip(
        actual,
        small_results,
        strict=True,
    ):

        assert_records_equal(left, right)


def test_iterator_partial_consumption(
    small_design,
):

    iterator = iter_batch_results(small_design)

    try:

        rows = list(islice(iterator, 4))

        assert len(rows) == 4

        assert all(
            row["calculation_status"] == "COMPLETED"
            for row in rows
        )

    finally:

        iterator.close()


def test_default_iterator_argument():

    implicit = iter_batch_results()

    explicit = iter_batch_results(
        ParametricGridDesign()
    )

    try:

        assert_records_equal(
            next(implicit),
            next(explicit),
        )

    finally:

        implicit.close()

        explicit.close()


# ============================================================
# BASELINE NUMERICAL REGRESSION
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_calculation_completed(
    baseline_results,
    fluid,
):

    assert (
        baseline_results[fluid]["calculation_status"]
        == "COMPLETED"
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_COP(
    baseline_results,
    fluid,
):

    assert_close(
        baseline_results[fluid]["COP_electric"],
        BASELINE_COP[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_cycle_validity(
    baseline_results,
    fluid,
):

    assert (
        baseline_results[fluid]["cycle_valid"]
        == BASELINE_VALIDITY[fluid]
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_thermal_screen(
    baseline_results,
    fluid,
):

    assert (
        baseline_results[fluid][
            "preliminary_coupling_screen_pass"
        ]
        == BASELINE_VALIDITY[fluid]
    )


def test_two_phase_discharge_retained(
    baseline_results,
):

    row = baseline_results["R1336mzz(Z)"]

    assert row["calculation_status"] == "COMPLETED"

    assert not row["cycle_valid"]

    assert not row["actual_vapour_endpoint"]

    assert_close(
        row["actual_discharge_quality"],
        0.96204650760045096,
    )

    assert_close(
        row["actual_discharge_liquid_mass_fraction"],
        0.037953492399549038,
    )


# ============================================================
# DIRECT API EQUIVALENCE
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_baseline_direct_cycle_API(
    baseline_results,
    fluid,
):

    batch = baseline_results[fluid]

    direct = solve_cycle(
        cycle_design_from_record(batch)
    )

    assert set(direct) == set(RESULT_FIELDS)

    for field in RESULT_FIELDS:

        assert_equal_value(
            batch[field],
            direct[field],
        )


def test_small_grid_direct_cycle_API(
    small_results,
):

    comparisons = 0

    for row in small_results:

        direct = solve_cycle(
            cycle_design_from_record(row)
        )

        for field in RESULT_FIELDS:

            assert_equal_value(
                row[field],
                direct[field],
            )

            comparisons += 1

    assert comparisons == 96 * 41


def test_no_calculation_failures(small_results):

    assert all(
        row["calculation_status"] == "COMPLETED"
        for row in small_results
    )


# ============================================================
# REFERENCE ENVIRONMENT TEMPERATURE PROPAGATION
# ============================================================


@pytest.mark.parametrize(
    "reference_temperature",
    [273.15, 298.15, 310.0, 330.0],
)
def test_reference_temperature_API_mapping(
    reference_temperature,
):

    design = make_design(
        reference_temperature_K=reference_temperature,
    )

    for row in solve_batch(design):

        assert (
            row["reference_temperature_K"]
            == reference_temperature
        )

        direct_design = cycle_design_from_record(row)

        assert (
            direct_design.reference_environment_temperature_K
            == reference_temperature
        )

        direct = solve_cycle(direct_design)

        for field in RESULT_FIELDS:

            assert_equal_value(
                row[field],
                direct[field],
            )


@pytest.mark.parametrize(
    "reference_temperature",
    [280.0, 310.0, 330.0],
)
def test_exergy_reference_temperature_scaling(
    baseline_results,
    reference_temperature,
):

    design = make_design(
        reference_temperature_K=reference_temperature,
    )

    ratio = reference_temperature / 298.15

    for row in solve_batch(design):

        baseline = baseline_results[row["fluid"]]

        assert_close(
            row["COP_electric"],
            baseline["COP_electric"],
        )

        for field in (
            "compressor_exergy_destruction_kW",
            "expansion_exergy_destruction_kW",
            "two_component_exergy_destruction_kW",
        ):

            assert_close(
                row[field],
                baseline[field] * ratio,
            )


# ============================================================
# CAPACITY AND MOTOR EFFICIENCY
# ============================================================


@pytest.mark.parametrize(
    "capacity",
    [100.0, 250.0, 750.0, 1000.0],
)
def test_batch_capacity_scaling(
    baseline_results,
    capacity,
):

    design = make_design(
        heating_capacity_kW=capacity,
    )

    ratio = capacity / 500.0

    for row in solve_batch(design):

        baseline = baseline_results[row["fluid"]]

        assert_close(
            row["COP_electric"],
            baseline["COP_electric"],
        )

        for field in (
            "condenser_capacity_kW",
            "evaporator_capacity_kW",
            "compressor_shaft_power_kW",
            "compressor_electric_power_kW",
            "refrigerant_mass_flow_kg_s",
            "suction_volume_flow_m3_h",
            "two_component_exergy_destruction_kW",
        ):

            assert_close(
                row[field],
                baseline[field] * ratio,
            )


@pytest.mark.parametrize(
    "efficiency",
    [0.80, 0.90, 0.95, 1.0],
)
def test_batch_motor_efficiency(efficiency):

    design = make_design(
        motor_efficiency=efficiency,
    )

    for row in solve_batch(design):

        assert_close(
            row["compressor_electric_power_kW"],
            row["compressor_shaft_power_kW"]
            / efficiency,
        )

        assert_close(
            row["COP_electric"],
            row["COP_cycle"] * efficiency,
        )


# ============================================================
# INVALID OPERATING DOMAIN
# ============================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {
            "condensation_temperatures_C": (180.0,),
        },
        {
            "evaporation_temperatures_C": (130.0,),
        },
        {
            "evaporation_temperatures_C": (125.0,),
        },
        {
            "evaporation_temperatures_C": (-250.0,),
        },
        {
            "subcooling_values_K": (500.0,),
        },
    ],
)
def test_invalid_domain_not_calculated(overrides):

    design = make_design(**overrides)

    rows = solve_batch(design)

    assert len(rows) == 3

    for row in rows:

        assert not row["cycle_input_domain_pass"]

        assert (
            row["calculation_status"]
            == "NOT_CALCULATED"
        )

        assert (
            row["classification"]
            == "REJECTED_INPUT_DOMAIN"
        )

        assert not row["cycle_valid"]

        assert not row[
            "preliminary_coupling_screen_pass"
        ]

        assert set(RESULT_FIELDS).issubset(row)


def test_mixed_valid_and_invalid_scenarios():

    design = make_design(
        fluids=("R1233zd(E)",),
        condensation_temperatures_C=(
            125.0,
            180.0,
        ),
    )

    rows = solve_batch(design)

    assert len(rows) == 2

    assert rows[0]["calculation_status"] == "COMPLETED"

    assert rows[0]["cycle_valid"]

    assert (
        rows[1]["calculation_status"]
        == "NOT_CALCULATED"
    )

    assert not rows[1]["cycle_valid"]


def test_thermal_rejection_does_not_prevent_calculation():

    design = make_design(
        fluids=("R1233zd(E)",),
        source_temperature_C=70.0,
    )

    row = solve_batch(design)[0]

    assert not row["input_thermal_screen_pass"]

    assert row["cycle_input_domain_pass"]

    assert row["calculation_status"] == "COMPLETED"

    assert row["cycle_valid"]

    assert not row["preliminary_coupling_screen_pass"]


# ============================================================
# FLOATING-POINT PRECISION
# ============================================================


def test_adjacent_efficiency_values_preserved():

    efficiency_a = 0.85

    efficiency_b = math.nextafter(
        efficiency_a,
        math.inf,
    )

    design = make_design(
        fluids=("R1233zd(E)",),
        compressor_efficiencies=(
            efficiency_a,
            efficiency_b,
        ),
    )

    rows = solve_batch(design)

    assert len(rows) == 2

    assert float(
        rows[0]["compressor_isentropic_efficiency"]
    ).hex() == efficiency_a.hex()

    assert float(
        rows[1]["compressor_isentropic_efficiency"]
    ).hex() == efficiency_b.hex()

    assert (
        scenario_key(rows[0])
        != scenario_key(rows[1])
    )

    for row in rows:

        direct = solve_cycle(
            cycle_design_from_record(row)
        )

        for field in RESULT_FIELDS:

            assert_equal_value(
                row[field],
                direct[field],
            )


# ============================================================
# DETERMINISTIC REPRODUCIBILITY
# ============================================================


def test_repeated_batch_calculation(
    baseline_design,
):

    first = solve_batch(baseline_design)

    second = solve_batch(baseline_design)

    assert len(first) == len(second)

    for left, right in zip(
        first,
        second,
        strict=True,
    ):

        assert_records_equal(left, right)


def test_fluid_order_independent_results(
    baseline_design,
    baseline_results,
):

    design = replace(
        baseline_design,
        fluids=tuple(reversed(FLUIDS)),
    )

    rows = solve_batch(design)

    assert tuple(
        row["fluid"]
        for row in rows
    ) == tuple(reversed(FLUIDS))

    for row in rows:

        baseline = baseline_results[row["fluid"]]

        for field in RESULT_FIELDS:

            assert_equal_value(
                row[field],
                baseline[field],
            )


# ============================================================
# CSV OUTPUT
# ============================================================


def test_batch_csv_roundtrip(
    tmp_path,
    baseline_design,
):

    expected = solve_batch(baseline_design)

    path = tmp_path / "batch.csv"

    write_batch_csv(path, baseline_design)

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as stream:

        actual = list(
            csv.DictReader(stream)
        )

    assert len(actual) == len(expected)

    for original, restored in zip(
        expected,
        actual,
        strict=True,
    ):

        assert set(original) == set(restored)

        for field, value in original.items():

            token = restored[field]

            if value is None:

                assert token == ""

            elif isinstance(value, bool):

                assert token.lower() == str(
                    value
                ).lower()

            elif isinstance(value, float):

                if math.isnan(value):

                    assert math.isnan(float(token))

                else:

                    assert float(token).hex() == value.hex()

            else:

                assert token == str(value)


def test_batch_csv_reproducibility(
    tmp_path,
    baseline_design,
):

    first = tmp_path / "batch_first.csv"

    second = tmp_path / "batch_second.csv"

    write_batch_csv(first, baseline_design)

    write_batch_csv(second, baseline_design)

    assert first.read_bytes() == second.read_bytes()


def test_batch_csv_refuses_overwrite(
    tmp_path,
    baseline_design,
):

    path = tmp_path / "protected_batch.csv"

    original = b"protected batch evidence\n"

    path.write_bytes(original)

    with pytest.raises(FileExistsError):

        write_batch_csv(path, baseline_design)

    assert path.read_bytes() == original

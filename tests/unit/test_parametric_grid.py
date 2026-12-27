"""
Permanent tests for configurable parametric grid generation.

The tests cover scenario counts, deterministic identifiers,
floating-point precision, operating-domain classification,
custom thermal conditions and CSV reproducibility.

No private research artifacts are required.
"""

from __future__ import annotations

import csv
import math

from collections import Counter
from dataclasses import FrozenInstanceError, replace
from itertools import islice

import numpy as np
import pytest

from geothermal_hthp.heat_pumps.parametric_grid import (
    ParametricGridDesign,
    generate_grid,
    iter_scenarios,
    scenario_key,
    write_grid_csv,
)


FLUIDS = (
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
)

EXPECTED_SCHEMA = {
    "scenario_id",
    "fluid",
    "historical_grid_scenario_id",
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
    "source_approach_K",
    "delivery_approach_K",
    "temperature_lift_K",
    "critical_temperature_margin_K",
    "source_hot_end_approach_K",
    "condensation_delivery_margin_K",
    "saturation_domain_pass",
    "subcooling_domain_pass",
    "input_thermal_screen_pass",
    "cycle_input_domain_pass",
    "is_common_baseline",
    "cycle_calculation_status",
}


@pytest.fixture(scope="module")
def default_design():

    return ParametricGridDesign()


@pytest.fixture(scope="module")
def small_design():

    return ParametricGridDesign(
        fluids=FLUIDS,
        evaporation_temperatures_C=(50.0, 60.0),
        condensation_temperatures_C=(120.0, 125.0),
        compressor_efficiencies=(0.75, 0.85),
        superheat_values_K=(10.0, 20.0),
        subcooling_values_K=(0.0, 5.0),
    )


@pytest.fixture(scope="module")
def small_grid(small_design):

    return generate_grid(small_design)


def single_point_design(**overrides):

    parameters = {
        "fluids": ("R1233zd(E)",),
        "evaporation_temperatures_C": (60.0,),
        "condensation_temperatures_C": (125.0,),
        "compressor_efficiencies": (0.75,),
        "superheat_values_K": (10.0,),
        "subcooling_values_K": (5.0,),
    }

    parameters.update(overrides)

    return ParametricGridDesign(**parameters)


# ============================================================
# DEFAULT DESIGN CONTRACT
# ============================================================


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("source_temperature_C", 80.0),
        ("industrial_temperature_C", 120.0),
        ("source_approach_K", 5.0),
        ("delivery_approach_K", 5.0),
        ("motor_efficiency", 0.95),
        ("heating_capacity_kW", 500.0),
        ("reference_temperature_K", 298.15),
    ],
)
def test_default_scalar_parameters(
    default_design,
    field,
    expected,
):

    assert getattr(
        default_design,
        field,
    ) == expected


def test_default_fluids(default_design):

    assert tuple(default_design.fluids) == FLUIDS


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        (
            "evaporation_temperatures_C",
            tuple(np.linspace(40.0, 80.0, 21)),
        ),
        (
            "condensation_temperatures_C",
            tuple(np.linspace(100.0, 150.0, 21)),
        ),
        (
            "compressor_efficiencies",
            tuple(np.linspace(0.60, 0.90, 7)),
        ),
        (
            "superheat_values_K",
            (5.0, 10.0, 15.0, 20.0),
        ),
        (
            "subcooling_values_K",
            (0.0, 5.0, 10.0, 15.0),
        ),
    ],
)
def test_default_axes_exact_binary64(
    default_design,
    field,
    expected,
):

    actual = getattr(
        default_design,
        field,
    )

    assert tuple(
        float(value).hex()
        for value in actual
    ) == tuple(
        float(value).hex()
        for value in expected
    )


def test_default_scenario_counts(default_design):

    assert default_design.scenarios_per_fluid == 49392

    assert default_design.scenario_count == 148176


def test_design_is_immutable(default_design):

    with pytest.raises(FrozenInstanceError):

        default_design.heating_capacity_kW = 1000.0


# ============================================================
# CUSTOM GRID GENERATION
# ============================================================


def test_custom_grid_count(
    small_design,
    small_grid,
):

    assert small_design.scenarios_per_fluid == 32

    assert small_design.scenario_count == 96

    assert len(small_grid) == 96


def test_custom_fluid_counts(small_grid):

    counts = Counter(
        row["fluid"]
        for row in small_grid
    )

    assert counts == {
        fluid: 32
        for fluid in FLUIDS
    }


def test_scenario_schema(small_grid):

    for row in small_grid:

        assert set(row) == EXPECTED_SCHEMA

        assert len(row) == 25


def test_unique_scenario_identifiers(small_grid):

    identifiers = [
        row["scenario_id"]
        for row in small_grid
    ]

    assert len(identifiers) == len(set(identifiers))


def test_unique_operating_keys(small_grid):

    keys = [
        scenario_key(row)
        for row in small_grid
    ]

    assert len(keys) == len(set(keys))


def test_deterministic_grid(
    small_design,
    small_grid,
):

    assert generate_grid(small_design) == small_grid


def test_iterator_list_equivalence(
    small_design,
    small_grid,
):

    assert list(
        iter_scenarios(small_design)
    ) == small_grid


def test_iterator_supports_partial_consumption(
    default_design,
):

    iterator = iter_scenarios(default_design)

    first = list(islice(iterator, 5))

    second = list(islice(iterator, 5))

    assert len(first) == 5

    assert len(second) == 5

    assert not (
        {
            row["scenario_id"]
            for row in first
        }
        & {
            row["scenario_id"]
            for row in second
        }
    )


def test_default_iterator_argument(default_design):

    implicit = next(iter_scenarios())

    explicit = next(
        iter_scenarios(default_design)
    )

    assert implicit == explicit


def test_fluid_order_preserved(
    small_design,
):

    design = replace(
        small_design,
        fluids=tuple(reversed(FLUIDS)),
    )

    rows = generate_grid(design)

    actual = tuple(
        dict.fromkeys(
            row["fluid"]
            for row in rows
        )
    )

    assert actual == tuple(reversed(FLUIDS))


def test_single_point_grid():

    design = single_point_design()

    rows = generate_grid(design)

    assert design.scenario_count == 1

    assert len(rows) == 1

    assert rows[0]["fluid"] == "R1233zd(E)"


def test_no_cycle_calculation_during_generation(
    small_grid,
):

    assert all(
        row["cycle_calculation_status"]
        == "NOT_EXECUTED"
        for row in small_grid
    )


# ============================================================
# FULL REFERENCE GRID REGRESSION
# ============================================================


def test_full_reference_grid_counts(
    default_design,
):

    counts = Counter()

    thermal_counts = Counter()

    baseline_counts = Counter()

    identifiers = set()

    keys = set()

    total = 0

    for row in iter_scenarios(default_design):

        total += 1

        fluid = row["fluid"]

        counts[fluid] += 1

        thermal_counts[fluid] += int(
            row["input_thermal_screen_pass"]
        )

        baseline_counts[fluid] += int(
            row["is_common_baseline"]
        )

        identifiers.add(
            row["scenario_id"]
        )

        keys.add(
            scenario_key(row)
        )

        assert row["saturation_domain_pass"]

        assert row["subcooling_domain_pass"]

        assert row["cycle_input_domain_pass"]

    assert total == 148176

    assert len(identifiers) == total

    assert len(keys) == total

    assert counts == {
        fluid: 49392
        for fluid in FLUIDS
    }

    assert thermal_counts == {
        fluid: 14784
        for fluid in FLUIDS
    }

    assert baseline_counts == {
        fluid: 1
        for fluid in FLUIDS
    }


def test_reference_baseline_identifiers(
    default_design,
):

    rows = [
        row
        for row in iter_scenarios(default_design)
        if row["is_common_baseline"]
    ]

    assert len(rows) == 3

    assert {
        row["scenario_id"]
        for row in rows
    } == {
        "MR-01-024694",
        "MR-02-024694",
        "MR-03-024694",
    }

    for row in rows:

        assert (
            row["historical_grid_scenario_id"]
            == "CP-024694"
        )

        assert row["evaporation_temperature_C"] == 60.0

        assert row["condensation_temperature_C"] == 125.0

        assert row["compressor_isentropic_efficiency"] == 0.75

        assert row["superheat_K"] == 10.0

        assert row["subcooling_K"] == 5.0


# ============================================================
# FLOATING-POINT PRECISION
# ============================================================


def test_adjacent_binary64_values_have_distinct_keys():

    efficiency_a = 0.85

    efficiency_b = math.nextafter(
        efficiency_a,
        math.inf,
    )

    design = single_point_design(
        compressor_efficiencies=(
            efficiency_a,
            efficiency_b,
        ),
    )

    rows = generate_grid(design)

    assert len(rows) == 2

    assert (
        float(
            rows[0]["compressor_isentropic_efficiency"]
        ).hex()
        != float(
            rows[1]["compressor_isentropic_efficiency"]
        ).hex()
    )

    assert (
        scenario_key(rows[0])
        != scenario_key(rows[1])
    )


def test_scenario_key_accepts_csv_numeric_tokens():

    row = generate_grid(
        single_point_design()
    )[0]

    text_record = dict(row)

    for field in OPERATING_FIELDS:

        text_record[field] = format(
            row[field],
            ".17g",
        )

    assert (
        scenario_key(row)
        == scenario_key(text_record)
    )


def test_scenario_key_includes_fluid():

    row = generate_grid(
        single_point_design()
    )[0]

    alternative = dict(row)

    alternative["fluid"] = "R245fa"

    assert (
        scenario_key(row)
        != scenario_key(alternative)
    )


# ============================================================
# THERMAL SCREENING
# ============================================================


@pytest.mark.parametrize(
    ("source", "approach", "expected"),
    [
        (80.0, 5.0, True),
        (75.0, 5.0, True),
        (74.0, 5.0, False),
        (80.0, 10.0, True),
        (80.0, 11.0, False),
        (72.0, 2.0, True),
    ],
)
def test_source_temperature_screen(
    source,
    approach,
    expected,
):

    design = single_point_design(
        source_temperature_C=source,
        source_approach_K=approach,
    )

    row = generate_grid(design)[0]

    assert row["source_hot_end_approach_K"] == (
        source - 60.0 - 10.0
    )

    assert row["input_thermal_screen_pass"] is expected


@pytest.mark.parametrize(
    ("delivery", "approach", "expected"),
    [
        (120.0, 5.0, True),
        (121.0, 5.0, False),
        (123.0, 2.0, True),
        (124.0, 2.0, False),
        (115.0, 10.0, True),
        (115.0, 11.0, False),
    ],
)
def test_delivery_temperature_screen(
    delivery,
    approach,
    expected,
):

    design = single_point_design(
        industrial_temperature_C=delivery,
        delivery_approach_K=approach,
    )

    row = generate_grid(design)[0]

    assert row["condensation_delivery_margin_K"] == (
        125.0 - delivery
    )

    assert row["input_thermal_screen_pass"] is expected


def test_custom_scalar_parameters_propagated():

    design = single_point_design(
        source_temperature_C=95.0,
        industrial_temperature_C=115.0,
        source_approach_K=7.0,
        delivery_approach_K=8.0,
        motor_efficiency=0.88,
        heating_capacity_kW=750.0,
        reference_temperature_K=310.0,
    )

    row = generate_grid(design)[0]

    for field in (
        "source_temperature_C",
        "industrial_temperature_C",
        "source_approach_K",
        "delivery_approach_K",
        "motor_efficiency",
        "heating_capacity_kW",
        "reference_temperature_K",
    ):

        assert row[field] == getattr(
            design,
            field,
        )


# ============================================================
# OPERATING DOMAIN CLASSIFICATION
# ============================================================


@pytest.mark.parametrize(
    ("overrides", "expected"),
    [
        ({}, True),
        (
            {
                "condensation_temperatures_C": (180.0,),
            },
            False,
        ),
        (
            {
                "evaporation_temperatures_C": (130.0,),
            },
            False,
        ),
        (
            {
                "evaporation_temperatures_C": (125.0,),
            },
            False,
        ),
        (
            {
                "evaporation_temperatures_C": (-250.0,),
            },
            False,
        ),
    ],
)
def test_saturation_domain(
    overrides,
    expected,
):

    row = generate_grid(
        single_point_design(**overrides)
    )[0]

    assert row["saturation_domain_pass"] is expected

    if not expected:

        assert not row["cycle_input_domain_pass"]

        assert not row["input_thermal_screen_pass"]


def test_invalid_subcooling_domain_retained():

    row = generate_grid(
        single_point_design(
            subcooling_values_K=(500.0,),
        )
    )[0]

    assert row["saturation_domain_pass"]

    assert not row["subcooling_domain_pass"]

    assert not row["cycle_input_domain_pass"]

    assert row["cycle_calculation_status"] == "NOT_EXECUTED"


def test_temperature_lift_definition(small_grid):

    for row in small_grid:

        assert row["temperature_lift_K"] == (
            row["condensation_temperature_C"]
            - row["evaporation_temperature_C"]
        )


# ============================================================
# CSV SERIALIZATION
# ============================================================


def test_csv_roundtrip_exact_precision(tmp_path):

    design = single_point_design(
        compressor_efficiencies=(
            0.85,
            math.nextafter(0.85, math.inf),
        ),
    )

    expected = generate_grid(design)

    path = tmp_path / "grid.csv"

    write_grid_csv(path, design)

    with path.open(
        encoding="utf-8-sig",
        newline="",
    ) as stream:

        actual = list(
            csv.DictReader(stream)
        )

    assert len(actual) == len(expected)

    for left, right in zip(
        expected,
        actual,
        strict=True,
    ):

        assert set(left) == set(right)

        for field, value in left.items():

            if isinstance(value, bool):

                assert right[field].lower() == str(
                    value
                ).lower()

            elif isinstance(value, float):

                assert float(
                    right[field]
                ).hex() == value.hex()

            else:

                assert right[field] == str(value)

        assert (
            scenario_key(left)
            == scenario_key(right)
        )


def test_csv_reproducibility(
    tmp_path,
    small_design,
):

    first = tmp_path / "first.csv"

    second = tmp_path / "second.csv"

    write_grid_csv(first, small_design)

    write_grid_csv(second, small_design)

    assert first.read_bytes() == second.read_bytes()


def test_csv_refuses_overwrite(
    tmp_path,
    small_design,
):

    path = tmp_path / "protected.csv"

    original = b"protected research evidence\n"

    path.write_bytes(original)

    with pytest.raises(FileExistsError):

        write_grid_csv(path, small_design)

    assert path.read_bytes() == original


# ============================================================
# INVALID GRID DESIGNS
# ============================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {"fluids": ()},
        {"fluids": ("UnsupportedFluid",)},
        {"fluids": ("R245fa", "R245fa")},
        {"evaporation_temperatures_C": ()},
        {"evaporation_temperatures_C": (60.0, 60.0)},
        {"evaporation_temperatures_C": (float("nan"),)},
        {"evaporation_temperatures_C": (float("inf"),)},
        {"evaporation_temperatures_C": (-273.15,)},
        {"evaporation_temperatures_C": (True,)},
        {"condensation_temperatures_C": ()},
        {"condensation_temperatures_C": (-300.0,)},
        {"compressor_efficiencies": ()},
        {"compressor_efficiencies": (0.0,)},
        {"compressor_efficiencies": (-0.1,)},
        {"compressor_efficiencies": (1.01,)},
        {"compressor_efficiencies": (True,)},
        {"superheat_values_K": ()},
        {"superheat_values_K": (0.0,)},
        {"superheat_values_K": (-1.0,)},
        {"superheat_values_K": (40.01,)},
        {"subcooling_values_K": ()},
        {"subcooling_values_K": (-1.0,)},
        {"subcooling_values_K": (float("nan"),)},
        {"source_temperature_C": -273.15},
        {"industrial_temperature_C": -300.0},
        {"source_approach_K": 0.0},
        {"source_approach_K": -1.0},
        {"delivery_approach_K": 0.0},
        {"delivery_approach_K": float("inf")},
        {"motor_efficiency": 0.0},
        {"motor_efficiency": 1.01},
        {"heating_capacity_kW": 0.0},
        {"heating_capacity_kW": -500.0},
        {"heating_capacity_kW": True},
        {"reference_temperature_K": 0.0},
        {"reference_temperature_K": float("nan")},
    ],
)
def test_invalid_grid_design(overrides):

    with pytest.raises((ValueError, TypeError)):

        single_point_design(**overrides)

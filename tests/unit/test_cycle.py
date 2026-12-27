"""
Permanent regression tests for the heat pump cycle solver.

The tests cover reference operating conditions, refrigerant
phase behaviour, energy conservation, compressor performance,
capacity scaling and invalid design inputs.

Reference values originate from the verified HP-02 numerical
research workflow.

These tests establish numerical reproducibility and physical
consistency, not independent experimental validation.
"""

from __future__ import annotations

import math

from dataclasses import replace

import pytest

from geothermal_hthp.heat_pumps.cycle import (
    CycleDesign,
    solve_cycle,
)


FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

VALID_BASELINE_FLUIDS = (
    "R1233zd(E)",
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


@pytest.fixture(scope="module")
def baseline_design():

    return CycleDesign()


@pytest.fixture(scope="module")
def baseline_result(baseline_design):

    return solve_cycle(baseline_design)


@pytest.fixture(scope="module")
def refrigerant_results():

    return {
        fluid: solve_cycle(
            CycleDesign(fluid=fluid)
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
        ("source_temperature_C", 80.0),
        ("industrial_temperature_C", 120.0),
        ("evaporation_temperature_C", 60.0),
        ("condensation_temperature_C", 125.0),
        ("superheat_K", 10.0),
        ("subcooling_K", 5.0),
        ("compressor_isentropic_efficiency", 0.75),
        ("motor_efficiency", 0.95),
        ("heating_capacity_kW", 500.0),
        ("reference_environment_temperature_K", 298.15),
    ],
)
def test_default_design(
    baseline_design,
    field,
    expected,
):

    assert getattr(
        baseline_design,
        field,
    ) == expected


def test_design_is_immutable(baseline_design):

    from dataclasses import FrozenInstanceError

    with pytest.raises(FrozenInstanceError):

        baseline_design.heating_capacity_kW = 1000.0


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("temperature_lift_K", 65.0),
        ("source_hot_end_approach_K", 10.0),
        ("condensation_delivery_margin_K", 5.0),
        ("saturation_domain_pass", True),
        ("input_thermal_screen_pass", True),
    ],
)
def test_design_record(
    baseline_design,
    field,
    expected,
):

    record = baseline_design.to_record()

    assert record[field] == expected


# ============================================================
# BASELINE NUMERICAL REGRESSION
# ============================================================


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("COP_electric", 3.414939031922924),
        ("COP_cycle", 3.59467266518),
        ("COP_Carnot_reference", 6.12538461538),
        ("condenser_capacity_kW", 500.0),
        ("evaporator_capacity_kW", 360.905276621),
        ("compressor_shaft_power_kW", 139.094723379),
        ("compressor_electric_power_kW", 146.415498293),
        ("motor_loss_kW", 7.32077491466),
        ("refrigerant_mass_flow_kg_s", 3.66066313907),
        ("suction_volume_flow_m3_h", 664.478802141),
        ("specific_evaporator_heat_kJ_kg", 98.5901359701),
        ("specific_condenser_heat_kJ_kg", 136.587274219),
        ("specific_compressor_work_kJ_kg", 37.9971382491),
        ("compressor_exergy_destruction_kW", 25.7158140737),
        ("expansion_exergy_destruction_kW", 25.9542332304),
        ("two_component_exergy_destruction_kW", 51.6700473041),
    ],
)
def test_baseline_numerical_regression(
    baseline_result,
    field,
    expected,
):

    assert_close(
        baseline_result[field],
        expected,
    )


@pytest.mark.parametrize(
    ("field", "expected"),
    [
        ("calculation_status", "COMPLETED"),
        ("cycle_valid", True),
        ("actual_vapour_endpoint", True),
        ("preliminary_coupling_screen_pass", True),
        ("physical_checks_passed", 20),
        ("physical_checks_total", 20),
    ],
)
def test_baseline_classification(
    baseline_result,
    field,
    expected,
):

    assert baseline_result[field] == expected


def test_baseline_result_schema(baseline_result):

    expected = {
        "calculation_status",
        "classification",
        "cycle_valid",
        "reference_discharge_phase",
        "actual_discharge_phase",
        "reference_discharge_quality",
        "actual_discharge_quality",
        "actual_discharge_liquid_mass_fraction",
        "actual_vapour_endpoint",
        "condenser_outlet_condition",
        "evaporation_pressure_bar",
        "condensation_pressure_bar",
        "pressure_ratio",
        "compressor_discharge_temperature_C",
        "discharge_superheat_K",
        "discharge_enthalpy_margin_kJ_kg",
        "expansion_outlet_quality",
        "specific_evaporator_heat_kJ_kg",
        "specific_condenser_heat_kJ_kg",
        "specific_compressor_work_kJ_kg",
        "refrigerant_mass_flow_kg_s",
        "suction_volume_flow_m3_s",
        "suction_volume_flow_m3_h",
        "evaporator_capacity_kW",
        "condenser_capacity_kW",
        "compressor_shaft_power_kW",
        "compressor_electric_power_kW",
        "motor_loss_kW",
        "COP_cycle",
        "COP_electric",
        "COP_Carnot_reference",
        "above_saturation_Carnot_reference",
        "compressor_exergy_destruction_kW",
        "expansion_exergy_destruction_kW",
        "two_component_exergy_destruction_kW",
        "energy_balance_residual_J_kg",
        "physical_checks_passed",
        "physical_checks_total",
        "failed_checks",
        "preliminary_coupling_screen_pass",
        "error_message",
    }

    assert set(baseline_result) == expected

    assert len(baseline_result) == 41


# ============================================================
# REFRIGERANT COMPARISON
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_refrigerant_calculation_completed(
    refrigerant_results,
    fluid,
):

    assert (
        refrigerant_results[fluid]["calculation_status"]
        == "COMPLETED"
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_refrigerant_COP_regression(
    refrigerant_results,
    fluid,
):

    assert_close(
        refrigerant_results[fluid]["COP_electric"],
        BASELINE_COP[fluid],
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_refrigerant_validity(
    refrigerant_results,
    fluid,
):

    assert (
        refrigerant_results[fluid]["cycle_valid"]
        is BASELINE_VALIDITY[fluid]
    )


def test_reference_refrigerant_COP_order(
    refrigerant_results,
):

    reference = refrigerant_results["R1233zd(E)"]

    benchmark = refrigerant_results["R245fa"]

    assert reference["cycle_valid"]
    assert benchmark["cycle_valid"]

    assert (
        reference["COP_electric"]
        > benchmark["COP_electric"]
    )


def test_two_phase_actual_discharge(
    refrigerant_results,
):

    result = refrigerant_results["R1336mzz(Z)"]

    assert not result["cycle_valid"]

    assert not result["actual_vapour_endpoint"]

    assert not result[
        "preliminary_coupling_screen_pass"
    ]

    assert_close(
        result["actual_discharge_quality"],
        0.96204650760045096,
    )

    assert_close(
        result["actual_discharge_liquid_mass_fraction"],
        0.037953492399549038,
    )

    assert_close(
        result["actual_discharge_quality"]
        + result["actual_discharge_liquid_mass_fraction"],
        1.0,
    )


def test_alternative_refrigerant_higher_superheat():

    result = solve_cycle(
        CycleDesign(
            fluid="R1336mzz(Z)",
            superheat_K=20.0,
        )
    )

    assert result["cycle_valid"]

    assert result["actual_vapour_endpoint"]

    assert not result[
        "preliminary_coupling_screen_pass"
    ]

    assert_close(
        result["COP_electric"],
        3.4140959691456643,
    )


# ============================================================
# THERMODYNAMIC CONSERVATION
# ============================================================


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_specific_energy_balance(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["specific_condenser_heat_kJ_kg"],
        result["specific_evaporator_heat_kJ_kg"]
        + result["specific_compressor_work_kJ_kg"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_cycle_capacity_balance(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["condenser_capacity_kW"],
        result["evaporator_capacity_kW"]
        + result["compressor_shaft_power_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_electrical_energy_balance(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["compressor_electric_power_kW"],
        result["compressor_shaft_power_kW"]
        + result["motor_loss_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_mass_flow_balance(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["refrigerant_mass_flow_kg_s"]
        * result["specific_condenser_heat_kJ_kg"],
        result["condenser_capacity_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_electrical_COP_definition(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["COP_electric"],
        result["condenser_capacity_kW"]
        / result["compressor_electric_power_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_cycle_COP_definition(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["COP_cycle"],
        result["condenser_capacity_kW"]
        / result["compressor_shaft_power_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_pressure_ratio_definition(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert result["pressure_ratio"] > 1.0

    assert_close(
        result["pressure_ratio"],
        result["condensation_pressure_bar"]
        / result["evaporation_pressure_bar"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_suction_volume_conversion(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert_close(
        result["suction_volume_flow_m3_h"],
        result["suction_volume_flow_m3_s"]
        * 3600.0,
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_exergy_destruction_balance(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert (
        result["compressor_exergy_destruction_kW"]
        >= 0.0
    )

    assert (
        result["expansion_exergy_destruction_kW"]
        >= 0.0
    )

    assert_close(
        result["two_component_exergy_destruction_kW"],
        result["compressor_exergy_destruction_kW"]
        + result["expansion_exergy_destruction_kW"],
    )


@pytest.mark.parametrize(
    "fluid",
    VALID_BASELINE_FLUIDS,
)
def test_energy_balance_residual(
    refrigerant_results,
    fluid,
):

    result = refrigerant_results[fluid]

    assert abs(
        result["energy_balance_residual_J_kg"]
    ) < 1e-4


# ============================================================
# CAPACITY SCALING
# ============================================================


@pytest.mark.parametrize(
    "capacity",
    [100.0, 250.0, 1000.0, 2000.0],
)
def test_capacity_scaling(
    baseline_design,
    baseline_result,
    capacity,
):

    result = solve_cycle(
        replace(
            baseline_design,
            heating_capacity_kW=capacity,
        )
    )

    ratio = (
        capacity
        / baseline_design.heating_capacity_kW
    )

    assert result["cycle_valid"]

    extensive_fields = (
        "condenser_capacity_kW",
        "evaporator_capacity_kW",
        "compressor_shaft_power_kW",
        "compressor_electric_power_kW",
        "motor_loss_kW",
        "refrigerant_mass_flow_kg_s",
        "suction_volume_flow_m3_s",
        "suction_volume_flow_m3_h",
        "compressor_exergy_destruction_kW",
        "expansion_exergy_destruction_kW",
        "two_component_exergy_destruction_kW",
    )

    for field in extensive_fields:

        assert_close(
            result[field],
            baseline_result[field] * ratio,
        )

    intensive_fields = (
        "COP_cycle",
        "COP_electric",
        "pressure_ratio",
        "compressor_discharge_temperature_C",
        "specific_evaporator_heat_kJ_kg",
        "specific_condenser_heat_kJ_kg",
        "specific_compressor_work_kJ_kg",
    )

    for field in intensive_fields:

        assert_close(
            result[field],
            baseline_result[field],
        )


# ============================================================
# MOTOR EFFICIENCY
# ============================================================


@pytest.mark.parametrize(
    "efficiency",
    [0.80, 0.90, 0.95, 1.0],
)
def test_motor_efficiency(
    baseline_design,
    baseline_result,
    efficiency,
):

    result = solve_cycle(
        replace(
            baseline_design,
            motor_efficiency=efficiency,
        )
    )

    assert result["cycle_valid"]

    assert_close(
        result["compressor_shaft_power_kW"],
        baseline_result["compressor_shaft_power_kW"],
    )

    assert_close(
        result["compressor_electric_power_kW"],
        result["compressor_shaft_power_kW"]
        / efficiency,
    )

    assert_close(
        result["COP_electric"],
        result["COP_cycle"] * efficiency,
    )

    assert_close(
        result["motor_loss_kW"],
        result["compressor_electric_power_kW"]
        - result["compressor_shaft_power_kW"],
    )


# ============================================================
# OPERATING PARAMETER SENSITIVITY
# ============================================================


def test_evaporation_temperature_sensitivity(
    baseline_design,
    baseline_result,
):

    result = solve_cycle(
        replace(
            baseline_design,
            evaporation_temperature_C=62.0,
        )
    )

    assert result["cycle_valid"]

    assert (
        result["COP_electric"]
        > baseline_result["COP_electric"]
    )

    assert (
        result["pressure_ratio"]
        < baseline_result["pressure_ratio"]
    )


def test_condensation_temperature_sensitivity(
    baseline_design,
    baseline_result,
):

    result = solve_cycle(
        replace(
            baseline_design,
            condensation_temperature_C=127.5,
        )
    )

    assert result["cycle_valid"]

    assert (
        result["COP_electric"]
        < baseline_result["COP_electric"]
    )

    assert (
        result["pressure_ratio"]
        > baseline_result["pressure_ratio"]
    )


def test_compressor_efficiency_sensitivity(
    baseline_design,
    baseline_result,
):

    result = solve_cycle(
        replace(
            baseline_design,
            compressor_isentropic_efficiency=0.80,
        )
    )

    assert result["cycle_valid"]

    assert (
        result["COP_electric"]
        > baseline_result["COP_electric"]
    )

    assert (
        result["specific_compressor_work_kJ_kg"]
        < baseline_result["specific_compressor_work_kJ_kg"]
    )


def test_zero_subcooling_is_supported(
    baseline_design,
):

    result = solve_cycle(
        replace(
            baseline_design,
            subcooling_K=0.0,
        )
    )

    assert (
        result["calculation_status"]
        == "COMPLETED"
    )

    assert result["cycle_valid"]

    assert result["COP_electric"] > 0.0


# ============================================================
# THERMAL SCREENING SEPARATION
# ============================================================


def test_source_temperature_does_not_change_cycle(
    baseline_design,
    baseline_result,
):

    result = solve_cycle(
        replace(
            baseline_design,
            source_temperature_C=70.0,
        )
    )

    assert result["cycle_valid"]

    assert not result[
        "preliminary_coupling_screen_pass"
    ]

    assert_close(
        result["COP_electric"],
        baseline_result["COP_electric"],
    )

    assert_close(
        result["compressor_shaft_power_kW"],
        baseline_result["compressor_shaft_power_kW"],
    )


def test_delivery_temperature_does_not_change_cycle(
    baseline_design,
    baseline_result,
):

    result = solve_cycle(
        replace(
            baseline_design,
            industrial_temperature_C=125.0,
        )
    )

    assert result["cycle_valid"]

    assert not result[
        "preliminary_coupling_screen_pass"
    ]

    assert_close(
        result["COP_electric"],
        baseline_result["COP_electric"],
    )


def test_reference_environment_exergy_scaling(
    baseline_design,
    baseline_result,
):

    temperature = 310.0

    result = solve_cycle(
        replace(
            baseline_design,
            reference_environment_temperature_K=temperature,
        )
    )

    ratio = (
        temperature
        / baseline_design.reference_environment_temperature_K
    )

    assert_close(
        result["COP_electric"],
        baseline_result["COP_electric"],
    )

    assert_close(
        result["compressor_exergy_destruction_kW"],
        baseline_result["compressor_exergy_destruction_kW"]
        * ratio,
    )

    assert_close(
        result["expansion_exergy_destruction_kW"],
        baseline_result["expansion_exergy_destruction_kW"]
        * ratio,
    )


# ============================================================
# INVALID DESIGN INPUTS
# ============================================================


@pytest.mark.parametrize(
    "overrides",
    [
        {"fluid": "UnsupportedFluid"},
        {"heating_capacity_kW": 0.0},
        {"heating_capacity_kW": -500.0},
        {"heating_capacity_kW": float("nan")},
        {"heating_capacity_kW": float("inf")},
        {"heating_capacity_kW": True},
        {"motor_efficiency": 0.0},
        {"motor_efficiency": -0.1},
        {"motor_efficiency": 1.01},
        {"compressor_isentropic_efficiency": 0.0},
        {"compressor_isentropic_efficiency": -0.1},
        {"compressor_isentropic_efficiency": 1.01},
        {"superheat_K": 0.0},
        {"superheat_K": -1.0},
        {"subcooling_K": -1.0},
        {"reference_environment_temperature_K": 0.0},
        {"reference_environment_temperature_K": -1.0},
        {"source_temperature_C": -273.15},
        {"industrial_temperature_C": -300.0},
        {"evaporation_temperature_C": float("nan")},
        {"condensation_temperature_C": float("inf")},
        {"evaporation_temperature_C": 125.0},
        {"evaporation_temperature_C": 130.0},
        {"condensation_temperature_C": 180.0},
        {"evaporation_temperature_C": -250.0},
        {"subcooling_K": 500.0},
    ],
)
def test_invalid_design_inputs(overrides):

    with pytest.raises((ValueError, TypeError)):

        CycleDesign(**overrides)


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {},
        "R1233zd(E)",
        500,
        True,
    ],
)
def test_invalid_solver_argument(invalid):

    with pytest.raises(TypeError):

        solve_cycle(invalid)


# ============================================================
# DETERMINISTIC REPRODUCIBILITY
# ============================================================


@pytest.mark.parametrize("fluid", FLUIDS)
def test_repeated_calculation_reproducibility(
    fluid,
):

    design = CycleDesign(fluid=fluid)

    first = solve_cycle(design)

    second = solve_cycle(design)

    assert set(first) == set(second)

    for field in first:

        left = first[field]
        right = second[field]

        if isinstance(left, float):

            assert_close(left, right)

        else:

            assert left == right

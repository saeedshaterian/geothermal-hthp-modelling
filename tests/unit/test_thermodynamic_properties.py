"""Thermodynamic reference ranges and physical consistency checks."""

import math

import pytest
from CoolProp.CoolProp import PropsSI


FLUIDS = (
    "Water",
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
    "R134a",
    "CO2",
)

HTHP_CANDIDATES = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

ATMOSPHERIC_PRESSURE_PA = 101325.0

CONDENSER_TEMPERATURE_K = 398.15

ROUND_TRIP_TOLERANCE_K = 1e-5


# T01: Reference properties of water


def test_water_density_at_25_celsius():
    density = PropsSI(
        "D",
        "T", 298.15,
        "P", ATMOSPHERIC_PRESSURE_PA,
        "Water",
    )

    assert 996.0 < density < 998.0


def test_water_specific_heat_at_25_celsius():
    cp = PropsSI(
        "C",
        "T", 298.15,
        "P", ATMOSPHERIC_PRESSURE_PA,
        "Water",
    )

    assert 4170.0 < cp < 4190.0


def test_water_normal_boiling_temperature():
    temperature = PropsSI(
        "T",
        "P", ATMOSPHERIC_PRESSURE_PA,
        "Q", 0,
        "Water",
    )

    assert 373.0 < temperature < 373.3


def test_water_latent_heat_at_atmospheric_pressure():
    liquid = PropsSI(
        "H",
        "P", ATMOSPHERIC_PRESSURE_PA,
        "Q", 0,
        "Water",
    )

    vapour = PropsSI(
        "H",
        "P", ATMOSPHERIC_PRESSURE_PA,
        "Q", 1,
        "Water",
    )

    latent_heat = vapour - liquid

    assert 2.24e6 < latent_heat < 2.27e6


# T02: Critical temperatures


@pytest.mark.parametrize("fluid", FLUIDS)
def test_positive_critical_temperature(fluid):
    temperature = PropsSI("Tcrit", fluid)

    assert math.isfinite(temperature)
    assert temperature > 0.0


# T03: Critical pressures


@pytest.mark.parametrize("fluid", FLUIDS)
def test_positive_critical_pressure(fluid):
    pressure = PropsSI("pcrit", fluid)

    assert math.isfinite(pressure)
    assert pressure > 0.0


# T04: Critical and triple point ordering


@pytest.mark.parametrize("fluid", FLUIDS)
def test_critical_temperature_above_triple_point(fluid):
    critical = PropsSI("Tcrit", fluid)
    triple = PropsSI("Ttriple", fluid)

    assert 0.0 < triple < critical


# T05: Liquid water state reconstruction


@pytest.mark.parametrize(
    "temperature",
    [293.15, 313.15, 333.15, 353.15],
)
def test_water_temperature_enthalpy_round_trip(temperature):
    pressure = 300000.0

    enthalpy = PropsSI(
        "H",
        "T", temperature,
        "P", pressure,
        "Water",
    )

    recovered = PropsSI(
        "T",
        "P", pressure,
        "H", enthalpy,
        "Water",
    )

    assert recovered == pytest.approx(
        temperature,
        abs=ROUND_TRIP_TOLERANCE_K,
        rel=0,
    )


# T06: Superheated refrigerant state reconstruction


@pytest.mark.parametrize("fluid", HTHP_CANDIDATES)
def test_superheated_refrigerant_round_trip(fluid):
    evaporation_temperature = 333.15
    superheat = 10.0

    pressure = PropsSI(
        "P",
        "T", evaporation_temperature,
        "Q", 1,
        fluid,
    )

    suction_temperature = evaporation_temperature + superheat

    enthalpy = PropsSI(
        "H",
        "T", suction_temperature,
        "P", pressure,
        fluid,
    )

    recovered = PropsSI(
        "T",
        "P", pressure,
        "H", enthalpy,
        fluid,
    )

    assert recovered == pytest.approx(
        suction_temperature,
        abs=ROUND_TRIP_TOLERANCE_K,
        rel=0,
    )


# T07: Saturation pressure behaviour


@pytest.mark.parametrize("fluid", HTHP_CANDIDATES)
def test_saturation_pressure_increases_with_temperature(fluid):
    lower = PropsSI(
        "P", "T", 323.15, "Q", 0, fluid
    )

    upper = PropsSI(
        "P", "T", 343.15, "Q", 0, fluid
    )

    assert 0.0 < lower < upper


# T08: Enthalpy of vaporisation


@pytest.mark.parametrize("fluid", HTHP_CANDIDATES)
def test_positive_refrigerant_latent_heat(fluid):
    temperature = 333.15

    liquid = PropsSI(
        "H", "T", temperature, "Q", 0, fluid
    )

    vapour = PropsSI(
        "H", "T", temperature, "Q", 1, fluid
    )

    assert vapour - liquid > 0.0


# T09: Subcritical condensation screening


@pytest.mark.parametrize("fluid", HTHP_CANDIDATES)
def test_candidate_condenser_below_critical_temperature(fluid):
    critical = PropsSI("Tcrit", fluid)

    assert CONDENSER_TEMPERATURE_K < critical

    pressure = PropsSI(
        "P",
        "T", CONDENSER_TEMPERATURE_K,
        "Q", 0,
        fluid,
    )

    critical_pressure = PropsSI("pcrit", fluid)

    assert 0.0 < pressure < critical_pressure


# T10: Fluids exceeding their conventional condensation limit


@pytest.mark.parametrize("fluid", ["R134a", "CO2"])
def test_condenser_temperature_above_critical_limit(fluid):
    critical = PropsSI("Tcrit", fluid)

    assert CONDENSER_TEMPERATURE_K > critical

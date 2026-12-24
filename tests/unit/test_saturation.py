"""Regression and physical consistency tests for saturation properties."""

from dataclasses import FrozenInstanceError

import pytest

from geothermal_hthp.thermodynamics.saturation import (
    SUPPORTED_FLUIDS,
    critical_properties,
    saturation_state,
)

FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")

TEMPERATURES = (303.15, 333.15, 398.15)

# Rounded regression values calculated with CoolProp 8.1.0.
# Temperatures are in K, pressures in bar and latent heats in kJ/kg.
REFERENCE = (
    ("R1233zd(E)", 333.15, 3.914815, 171.614971),
    ("R1233zd(E)", 398.15, 17.395505, 117.743531),
    ("R1336mzz(Z)", 333.15, 2.446672, 151.333261),
    ("R1336mzz(Z)", 398.15, 12.203908, 107.097056),
    ("R245fa", 333.15, 4.624589, 169.119483),
    ("R245fa", 398.15, 21.319877, 105.136173),
)


@pytest.mark.parametrize("fluid", FLUIDS)
def test_critical_properties(fluid):
    """Check characteristic temperatures and critical pressure."""
    critical = critical_properties(fluid)

    assert fluid in SUPPORTED_FLUIDS
    assert critical.fluid == fluid
    assert 0 < critical.triple_temperature_k < critical.temperature_k
    assert critical.pressure_pa > 0
    assert critical.temperature_k > 398.15


@pytest.mark.parametrize(
    ("fluid", "temperature", "pressure", "_latent"),
    REFERENCE,
)
def test_reference_saturation_pressure(fluid, temperature, pressure, _latent):
    """Reproduce reference saturation pressures and pressure conversion."""
    state = saturation_state(fluid, temperature)

    assert state.pressure_bar == pytest.approx(pressure, rel=1e-6)
    assert state.pressure_pa == pytest.approx(pressure * 1e5, rel=1e-6)


@pytest.mark.parametrize(
    ("fluid", "temperature", "_pressure", "latent"),
    REFERENCE,
)
def test_reference_latent_heat(fluid, temperature, _pressure, latent):
    """Reproduce specific enthalpies of vaporisation."""
    state = saturation_state(fluid, temperature)

    assert state.latent_heat_j_kg == pytest.approx(
        latent * 1000,
        rel=1e-6,
    )


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("temperature", TEMPERATURES)
def test_phase_density_ordering(fluid, temperature):
    """Check liquid and vapour density ordering."""
    state = saturation_state(fluid, temperature)

    assert state.liquid_density_kg_m3 > state.vapour_density_kg_m3 > 0


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("temperature", TEMPERATURES)
def test_phase_equilibrium(fluid, temperature):
    """Check the equilibrium identity h_fg = T times s_fg."""
    state = saturation_state(fluid, temperature)

    delta_h = state.vapour_enthalpy_j_kg - state.liquid_enthalpy_j_kg
    delta_s = state.vapour_entropy_j_kg_k - state.liquid_entropy_j_kg_k

    assert delta_h > 0
    assert delta_s > 0
    assert delta_h == pytest.approx(temperature * delta_s, rel=1e-8)


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("temperature", TEMPERATURES)
def test_reduced_properties(fluid, temperature):
    """Check the definitions of reduced temperature and pressure."""
    state = saturation_state(fluid, temperature)
    critical = critical_properties(fluid)

    assert 0 < state.reduced_temperature < 1
    assert 0 < state.reduced_pressure < 1

    assert state.reduced_temperature == pytest.approx(
        temperature / critical.temperature_k
    )

    assert state.reduced_pressure == pytest.approx(
        state.pressure_pa / critical.pressure_pa
    )

    assert state.critical_temperature_margin_k == pytest.approx(
        critical.temperature_k - temperature
    )

    assert state.temperature_c == pytest.approx(temperature - 273.15)


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("temperature", TEMPERATURES)
def test_specific_volumes(fluid, temperature):
    """Check reciprocal density and specific volume relationships."""
    state = saturation_state(fluid, temperature)

    assert state.liquid_specific_volume_m3_kg == pytest.approx(
        1.0 / state.liquid_density_kg_m3
    )

    assert state.vapour_specific_volume_m3_kg == pytest.approx(
        1.0 / state.vapour_density_kg_m3
    )

    assert (
        state.vapour_specific_volume_m3_kg
        > state.liquid_specific_volume_m3_kg
    )


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("temperature", (313.15, 333.15, 398.15))
def test_clapeyron_five_point_difference(fluid, temperature):
    """Compare the Clapeyron relation with a five-point derivative."""
    step = 1.0

    def pressure(offset):
        return saturation_state(
            fluid,
            temperature + offset * step,
        ).pressure_pa

    numerical = (
        pressure(-2)
        - 8 * pressure(-1)
        + 8 * pressure(1)
        - pressure(2)
    ) / (12 * step)

    state = saturation_state(fluid, temperature)

    assert numerical > 0
    assert state.clapeyron_slope_pa_k > 0

    assert numerical == pytest.approx(
        state.clapeyron_slope_pa_k,
        rel=1e-6,
    )


@pytest.mark.parametrize("fluid", FLUIDS)
def test_saturation_pressure_monotonicity(fluid):
    """Check pressure ordering across the investigated temperature range."""
    temperatures = (303.15, 333.15, 363.15, 398.15, 413.15)

    pressures = [
        saturation_state(fluid, temperature).pressure_pa
        for temperature in temperatures
    ]

    assert all(
        right > left for left, right in zip(pressures[:-1], pressures[1:], strict=True)
    )


@pytest.mark.parametrize(
    ("temperature", "exception"),
    (
        (float("nan"), ValueError),
        (float("inf"), ValueError),
        (float("-inf"), ValueError),
        (-1.0, ValueError),
        (500.0, ValueError),
        (True, TypeError),
    ),
)
def test_invalid_temperature(temperature, exception):
    """Reject invalid or physically inadmissible temperatures."""
    with pytest.raises(exception):
        saturation_state("R245fa", temperature)


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("boundary", ("critical", "triple"))
def test_saturation_domain_boundaries(fluid, boundary):
    """Reject the exact endpoints of the supported saturation interval."""
    critical = critical_properties(fluid)

    temperature = (
        critical.temperature_k
        if boundary == "critical"
        else critical.triple_temperature_k
    )

    with pytest.raises(ValueError, match="saturation domain"):
        saturation_state(fluid, temperature)


def test_unsupported_working_fluid():
    """Reject fluids outside the supported research set."""
    with pytest.raises(ValueError, match="Unsupported working fluid"):
        saturation_state("UnknownFluid", 333.15)


@pytest.mark.parametrize("fluid", FLUIDS)
def test_immutable_saturation_state(fluid):
    """Prevent accidental modification of calculated properties."""
    state = saturation_state(fluid, 333.15)

    with pytest.raises(FrozenInstanceError):
        state.pressure_pa = 0.0


@pytest.mark.parametrize(
    ("fluid", "expected_ratio"),
    (
        ("R1233zd(E)", 4.443506),
        ("R1336mzz(Z)", 4.987962),
        ("R245fa", 4.610113),
    ),
)
def test_reference_pressure_ratio(fluid, expected_ratio):
    """Check pressure ratios for the reference temperature lift."""
    evaporator = saturation_state(fluid, 333.15)
    condenser = saturation_state(fluid, 398.15)

    ratio = condenser.pressure_pa / evaporator.pressure_pa

    assert ratio > 1
    assert ratio == pytest.approx(expected_ratio, rel=1e-6)

"""Saturation properties for high-temperature heat pump modelling.

Temperatures are expressed in kelvin and pressures in pascals.
Specific thermodynamic properties use mass-based SI units.
"""

from dataclasses import dataclass
from math import isclose, isfinite

from CoolProp.CoolProp import PropsSI

SUPPORTED_FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)


@dataclass(frozen=True, slots=True)
class CriticalProperties:
    """Critical and triple-point temperatures and critical pressure."""

    fluid: str
    temperature_k: float
    pressure_pa: float
    triple_temperature_k: float


@dataclass(frozen=True, slots=True)
class SaturationState:
    """Liquid and vapour properties at a common saturation temperature."""

    fluid: str
    temperature_k: float
    pressure_pa: float
    liquid_density_kg_m3: float
    vapour_density_kg_m3: float
    liquid_enthalpy_j_kg: float
    vapour_enthalpy_j_kg: float
    liquid_entropy_j_kg_k: float
    vapour_entropy_j_kg_k: float
    critical_temperature_k: float
    critical_pressure_pa: float

    @property
    def temperature_c(self) -> float:
        """Return saturation temperature in degrees Celsius."""
        return self.temperature_k - 273.15

    @property
    def pressure_bar(self) -> float:
        """Return absolute saturation pressure in bar."""
        return self.pressure_pa / 1e5

    @property
    def latent_heat_j_kg(self) -> float:
        """Return the specific enthalpy of vaporisation."""
        return self.vapour_enthalpy_j_kg - self.liquid_enthalpy_j_kg

    @property
    def liquid_specific_volume_m3_kg(self) -> float:
        """Return the saturated liquid specific volume."""
        return 1.0 / self.liquid_density_kg_m3

    @property
    def vapour_specific_volume_m3_kg(self) -> float:
        """Return the saturated vapour specific volume."""
        return 1.0 / self.vapour_density_kg_m3

    @property
    def reduced_temperature(self) -> float:
        """Return temperature relative to the critical temperature."""
        return self.temperature_k / self.critical_temperature_k

    @property
    def reduced_pressure(self) -> float:
        """Return pressure relative to the critical pressure."""
        return self.pressure_pa / self.critical_pressure_pa

    @property
    def critical_temperature_margin_k(self) -> float:
        """Return the temperature difference below the critical point."""
        return self.critical_temperature_k - self.temperature_k

    @property
    def clapeyron_slope_pa_k(self) -> float:
        """Return the saturation pressure derivative in Pa/K."""
        volume_change = (
            self.vapour_specific_volume_m3_kg
            - self.liquid_specific_volume_m3_kg
        )
        return self.latent_heat_j_kg / (self.temperature_k * volume_change)


def critical_properties(fluid: str) -> CriticalProperties:
    """Return characteristic properties for a supported working fluid."""
    if fluid not in SUPPORTED_FLUIDS:
        raise ValueError(f"Unsupported working fluid: {fluid}")

    temperature = float(PropsSI("Tcrit", fluid))
    pressure = float(PropsSI("Pcrit", fluid))
    triple = float(PropsSI("Ttriple", fluid))

    if not all(isfinite(x) for x in (temperature, pressure, triple)):
        raise ValueError("Non-finite characteristic properties.")

    if not 0 < triple < temperature or pressure <= 0:
        raise ValueError("Invalid characteristic properties.")

    return CriticalProperties(
        fluid=fluid,
        temperature_k=temperature,
        pressure_pa=pressure,
        triple_temperature_k=triple,
    )


def saturation_state(fluid: str, temperature_k: float) -> SaturationState:
    """Calculate equilibrium properties strictly between triple and critical points."""
    if isinstance(temperature_k, bool):
        raise TypeError("Temperature must be a real numerical value.")

    temperature = float(temperature_k)

    if not isfinite(temperature):
        raise ValueError("Temperature must be finite.")

    critical = critical_properties(fluid)

    if not critical.triple_temperature_k < temperature < critical.temperature_k:
        raise ValueError("Temperature outside the saturation domain.")

    def evaluate(output: str, quality: int) -> float:
        value = float(
            PropsSI(output, "T", temperature, "Q", quality, fluid)
        )
        if not isfinite(value):
            raise ValueError(f"Non-finite property: {output}")
        return value

    pressure = evaluate("P", 0)
    vapour_pressure = evaluate("P", 1)

    if not isclose(pressure, vapour_pressure, rel_tol=1e-8):
        raise ValueError("Liquid and vapour saturation pressures differ.")

    state = SaturationState(
        fluid=fluid,
        temperature_k=temperature,
        pressure_pa=pressure,
        liquid_density_kg_m3=evaluate("Dmass", 0),
        vapour_density_kg_m3=evaluate("Dmass", 1),
        liquid_enthalpy_j_kg=evaluate("Hmass", 0),
        vapour_enthalpy_j_kg=evaluate("Hmass", 1),
        liquid_entropy_j_kg_k=evaluate("Smass", 0),
        vapour_entropy_j_kg_k=evaluate("Smass", 1),
        critical_temperature_k=critical.temperature_k,
        critical_pressure_pa=critical.pressure_pa,
    )

    if not 0 < state.pressure_pa < state.critical_pressure_pa:
        raise ValueError("Invalid saturation pressure.")

    if not state.liquid_density_kg_m3 > state.vapour_density_kg_m3 > 0:
        raise ValueError("Invalid phase density ordering.")

    if state.latent_heat_j_kg <= 0:
        raise ValueError("Non-positive latent heat.")

    entropy_change = state.vapour_entropy_j_kg_k - state.liquid_entropy_j_kg_k

    if entropy_change <= 0:
        raise ValueError("Non-positive entropy change.")

    if not isclose(
        state.latent_heat_j_kg,
        temperature * entropy_change,
        rel_tol=1e-7,
        abs_tol=1e-5,
    ):
        raise ValueError("Phase equilibrium identity failed.")

    return state

"""Verify the scientific computing environment and fluid properties."""

import math
import platform
import sys

from importlib.metadata import version

import matplotlib
import numpy as np
import pandas as pd
import pint

from CoolProp.CoolProp import PropsSI
from scipy.optimize import brentq


FLUIDS = (
    "Water",
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
    "R134a",
    "CO2",
)

PACKAGES = (
    "CoolProp",
    "numpy",
    "scipy",
    "pandas",
    "matplotlib",
    "pint",
)


def require(condition, message):
    """Raise an exception when a verification criterion is not met."""

    if not condition:
        raise RuntimeError(message)


def verify_packages():
    """Report the Python environment and scientific package versions."""

    require(
        sys.version_info >= (3, 12),
        "Python 3.12 or later is required.",
    )

    print("Python:", platform.python_version())
    print("Platform:", platform.system())
    print("Architecture:", platform.machine())

    for package in PACKAGES:
        print(f"{package:<16} {version(package)}")

    require(
        bool(matplotlib.__version__),
        "Matplotlib import failed.",
    )


def verify_numerical_methods():
    """Check linear algebra, root finding and unit conversion."""

    matrix = np.array([
        [3.0, 1.0],
        [1.0, 2.0],
    ])

    rhs = np.array([9.0, 8.0])

    solution = np.linalg.solve(matrix, rhs)

    require(
        np.allclose(solution, [2.0, 3.0]),
        "Linear algebra verification failed.",
    )

    root = brentq(
        lambda value: value**2 - 2.0,
        0.0,
        2.0,
    )

    require(
        math.isclose(root, math.sqrt(2.0), rel_tol=1e-10),
        "Root finding verification failed.",
    )

    frame = pd.DataFrame({
        "thermal_power_kW": [100.0, 200.0, 300.0],
    })

    require(
        math.isclose(frame["thermal_power_kW"].sum(), 600.0),
        "Data aggregation verification failed.",
    )

    units = pint.UnitRegistry()

    power = (1.0 * units.megawatt).to("kilowatt")

    require(
        math.isclose(power.magnitude, 1000.0),
        "Physical unit conversion failed.",
    )

    print("Linear algebra: PASS")
    print("Root finding: PASS")
    print("Data aggregation: PASS")
    print("Physical unit conversion: PASS")


def verify_water_properties():
    """Check representative liquid water and saturation properties."""

    temperature = 298.15
    pressure = 101325.0

    density = PropsSI(
        "D", "T", temperature, "P", pressure, "Water"
    )

    cp = PropsSI(
        "C", "T", temperature, "P", pressure, "Water"
    )

    boiling = PropsSI(
        "T", "P", pressure, "Q", 0, "Water"
    )

    require(
        996.0 < density < 998.0,
        "Unexpected water density.",
    )

    require(
        4170.0 < cp < 4190.0,
        "Unexpected water heat capacity.",
    )

    require(
        373.0 < boiling < 373.3,
        "Unexpected normal boiling temperature.",
    )

    print(f"Density: {density:.6f} kg/m3")
    print(f"Specific heat capacity: {cp:.6f} J/(kg K)")
    print(f"Normal boiling temperature: {boiling:.6f} K")


def verify_working_fluids():
    """Check critical properties for candidate working fluids."""

    print(f"{'Fluid':<18} {'Tcrit (C)':>12} {'Pcrit (MPa)':>15}")

    for fluid in FLUIDS:

        critical_temperature = PropsSI("Tcrit", fluid)
        critical_pressure = PropsSI("pcrit", fluid)

        require(
            math.isfinite(critical_temperature)
            and critical_temperature > 0.0,
            f"Invalid critical temperature for {fluid}.",
        )

        require(
            math.isfinite(critical_pressure)
            and critical_pressure > 0.0,
            f"Invalid critical pressure for {fluid}.",
        )

        print(
            f"{fluid:<18} "
            f"{critical_temperature - 273.15:12.4f} "
            f"{critical_pressure / 1e6:15.5f}"
        )

    print("Verified fluid models:", len(FLUIDS))


def verify_state_reconstruction():
    """Check pressure-enthalpy reconstruction of a superheated state."""

    fluid = "R1233zd(E)"

    evaporation_temperature = 333.15

    suction_temperature = evaporation_temperature + 10.0

    pressure = PropsSI(
        "P",
        "T", evaporation_temperature,
        "Q", 1,
        fluid,
    )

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

    error = abs(recovered - suction_temperature)

    require(
        error < 1e-5,
        "Thermodynamic state reconstruction failed.",
    )

    print("Refrigerant:", fluid)
    print(f"Suction pressure: {pressure / 1e5:.6f} bar")
    print(f"Suction temperature: {suction_temperature:.6f} K")
    print(f"Specific enthalpy: {enthalpy / 1000:.6f} kJ/kg")
    print(f"Temperature reconstruction error: {error:.6e} K")


def main():
    """Run the public scientific environment checks."""

    print("=" * 64)
    print("GEOTHERMAL AND INDUSTRIAL HEAT PUMP MODELLING")
    print("Scientific environment verification")
    print("=" * 64)

    print()
    print("1. Scientific computing environment")
    verify_packages()

    print()
    print("2. Numerical methods")
    verify_numerical_methods()

    print()
    print("3. Water reference properties")
    verify_water_properties()

    print()
    print("4. Working fluid properties")
    verify_working_fluids()

    print()
    print("5. Thermodynamic state reconstruction")
    verify_state_reconstruction()

    print()
    print("=" * 64)
    print("Scientific environment verification: PASS")
    print("=" * 64)


if __name__ == "__main__":
    main()

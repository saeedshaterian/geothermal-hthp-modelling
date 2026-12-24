"""Generate equilibrium saturation properties for candidate refrigerants.

The calculation uses the public thermodynamic property module.
The default temperature grid covers 30 to 140 degrees Celsius
at intervals of one kelvin.

Run from the repository root after installing the project package.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI

from geothermal_hthp.thermodynamics.saturation import (
    SUPPORTED_FLUIDS,
    saturation_state,
)

DEFAULT_OUTPUT = Path("outputs/thermodynamics/saturation_properties.csv")

TEMPERATURES_C = tuple(range(30, 141))


def calculate_record(fluid: str, temperature_c: float) -> dict:
    """Calculate one equilibrium state and its consistency indicators."""
    temperature_k = temperature_c + 273.15
    state = saturation_state(fluid, temperature_k)

    entropy_change = (
        state.vapour_entropy_j_kg_k
        - state.liquid_entropy_j_kg_k
    )

    equilibrium_error = abs(
        state.latent_heat_j_kg - temperature_k * entropy_change
    ) / state.latent_heat_j_kg

    vapour_pressure = float(
        PropsSI("P", "T", temperature_k, "Q", 1, fluid)
    )

    pressure_error = abs(
        state.pressure_pa - vapour_pressure
    ) / state.pressure_pa

    return {
        "fluid": fluid,
        "temperature_C": float(temperature_c),
        "temperature_K": temperature_k,
        "saturation_pressure_Pa": state.pressure_pa,
        "saturation_pressure_bar": state.pressure_bar,
        "liquid_density_kg_m3": state.liquid_density_kg_m3,
        "vapour_density_kg_m3": state.vapour_density_kg_m3,
        "liquid_enthalpy_kJ_kg": state.liquid_enthalpy_j_kg / 1000,
        "vapour_enthalpy_kJ_kg": state.vapour_enthalpy_j_kg / 1000,
        "latent_heat_kJ_kg": state.latent_heat_j_kg / 1000,
        "liquid_entropy_kJ_kgK": state.liquid_entropy_j_kg_k / 1000,
        "vapour_entropy_kJ_kgK": state.vapour_entropy_j_kg_k / 1000,
        "liquid_specific_volume_m3_kg": state.liquid_specific_volume_m3_kg,
        "vapour_specific_volume_m3_kg": state.vapour_specific_volume_m3_kg,
        "reduced_temperature": state.reduced_temperature,
        "reduced_pressure": state.reduced_pressure,
        "critical_temperature_margin_K": state.critical_temperature_margin_k,
        "equilibrium_relative_error": equilibrium_error,
        "pressure_relative_error": pressure_error,
    }


def validate_dataset(frame: pd.DataFrame) -> None:
    """Check completeness, phase ordering and equilibrium consistency."""
    expected_rows = len(SUPPORTED_FLUIDS) * len(TEMPERATURES_C)

    if frame.shape != (expected_rows, 19):
        raise ValueError(f"Unexpected dataset dimensions: {frame.shape}")

    if frame.isna().any().any():
        raise ValueError("Missing saturation properties.")

    if frame.duplicated(["fluid", "temperature_C"]).any():
        raise ValueError("Duplicate saturation states.")

    numerical = frame.select_dtypes(include="number")

    if not np.isfinite(numerical.to_numpy(dtype=float)).all():
        raise ValueError("Non-finite saturation properties.")

    if set(frame["fluid"]) != set(SUPPORTED_FLUIDS):
        raise ValueError("Unexpected working fluid inventory.")

    for fluid in SUPPORTED_FLUIDS:
        group = frame[frame["fluid"] == fluid].sort_values("temperature_C")

        if not np.array_equal(group["temperature_C"].to_numpy(), TEMPERATURES_C):
            raise ValueError(f"Incomplete temperature grid for {fluid}.")

        if not (np.diff(group["saturation_pressure_Pa"]) > 0).all():
            raise ValueError(f"Non-monotonic saturation pressure for {fluid}.")

        if not (group["liquid_density_kg_m3"] > group["vapour_density_kg_m3"]).all():
            raise ValueError(f"Invalid phase density ordering for {fluid}.")

        if not (group["vapour_density_kg_m3"] > 0).all():
            raise ValueError(f"Non-positive vapour density for {fluid}.")

        if not (group["latent_heat_kJ_kg"] > 0).all():
            raise ValueError(f"Non-positive latent heat for {fluid}.")

        if not (group["critical_temperature_margin_K"] > 0).all():
            raise ValueError(f"Critical temperature exceeded for {fluid}.")

        for column in ("reduced_temperature", "reduced_pressure"):
            if not ((group[column] > 0) & (group[column] < 1)).all():
                raise ValueError(f"Invalid {column} for {fluid}.")

        if group["equilibrium_relative_error"].max() > 1e-8:
            raise ValueError(f"Equilibrium identity failed for {fluid}.")

        if group["pressure_relative_error"].max() > 1e-8:
            raise ValueError(f"Saturation pressure mismatch for {fluid}.")


def generate_dataset() -> pd.DataFrame:
    """Generate the complete saturation property table."""
    records = [
        calculate_record(fluid, temperature)
        for fluid in SUPPORTED_FLUIDS
        for temperature in TEMPERATURES_C
    ]

    frame = pd.DataFrame.from_records(records)

    validate_dataset(frame)

    return frame


def write_dataset(frame: pd.DataFrame, output: Path) -> None:
    """Write a reproducible CSV without replacing different existing data."""
    validate_dataset(frame)

    payload = frame.to_csv(
        index=False,
        float_format="%.17g",
        lineterminator="\n",
    ).encode("utf-8")

    output.parent.mkdir(parents=True, exist_ok=True)

    if output.exists():
        if output.read_bytes() != payload:
            raise FileExistsError(
                f"Existing dataset differs. Choose a new output path: {output}"
            )
        print(f"Existing dataset verified: {output}")
        return

    with output.open("xb") as stream:
        stream.write(payload)

    if output.read_bytes() != payload:
        raise OSError("Dataset write verification failed.")

    print(f"Dataset created: {output}")


def main() -> None:
    """Run the saturation dataset generator."""
    parser = argparse.ArgumentParser(
        description="Generate refrigerant saturation properties."
    )

    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Destination CSV path.",
    )

    args = parser.parse_args()

    frame = generate_dataset()

    print("Saturation property dataset")
    print(f"Working fluids: {len(SUPPORTED_FLUIDS)}")
    print(f"States: {len(frame)}")
    print(f"Columns: {len(frame.columns)}")

    for fluid in SUPPORTED_FLUIDS:
        group = frame[frame["fluid"] == fluid]
        pressure = group["saturation_pressure_bar"]

        print(
            f"{fluid:15s} | "
            f"{len(group)} states | "
            f"{pressure.min():.6f} to {pressure.max():.6f} bar"
        )

    write_dataset(frame, args.output)

    print("Physical consistency: PASS")


if __name__ == "__main__":
    main()

'''Numerical verification of the Clapeyron equation.

The calculation uses a uniform 1 K saturation temperature grid.
Both finite-difference methods are evaluated on identical interior
states. This is a numerical consistency assessment, not an
independent experimental validation.
'''

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")
MAX_RELATIVE_ERROR = 1e-4


def require(condition, message):
    if not condition:
        raise ValueError(message)


def save_csv(path, frame):
    content = frame.to_csv(
        index=False,
        float_format="%.15g",
        lineterminator="\n",
    ).encode("utf-8")

    if path.exists():
        require(path.read_bytes() == content, f"Existing file differs: {path}")
        print("PRESERVED |", path.name)
    else:
        with path.open("xb") as stream:
            stream.write(content)
        print("CREATED |", path.name)


def calculate_verification(df):
    required_columns = {
        "fluid",
        "temperature_C",
        "temperature_K",
        "saturation_pressure_Pa",
        "liquid_specific_volume_m3_kg",
        "vapour_specific_volume_m3_kg",
        "latent_heat_kJ_kg",
        "vapour_density_kg_m3",
        "critical_temperature_margin_K",
    }

    require(required_columns.issubset(df.columns), "Missing input columns.")
    require(len(df) == 333, "Expected 333 saturation states.")
    require(set(df["fluid"]) == set(FLUIDS), "Unexpected fluid inventory.")
    require(not df.isna().any().any(), "Missing input values.")
    require(
        not df.duplicated(["fluid", "temperature_C"]).any(),
        "Duplicate saturation states.",
    )

    numeric = df[list(required_columns - {"fluid"})].to_numpy(dtype=float)
    require(np.isfinite(numeric).all(), "Non-finite input properties.")

    verification_frames = []
    summary_records = []
    screening_records = []

    for fluid in FLUIDS:
        group = (
            df.loc[df["fluid"] == fluid]
            .sort_values("temperature_K")
            .reset_index(drop=True)
        )

        require(len(group) == 111, f"Incorrect state count: {fluid}")

        temperature = group["temperature_K"].to_numpy(dtype=float)
        pressure = group["saturation_pressure_Pa"].to_numpy(dtype=float)
        temperature_c = group["temperature_C"].to_numpy(dtype=float)

        require(
            np.allclose(temperature_c, np.arange(30, 141), atol=1e-10, rtol=0),
            f"Unexpected temperature grid: {fluid}",
        )

        require(
            np.allclose(temperature, temperature_c + 273.15, atol=1e-10, rtol=0),
            f"Inconsistent temperature units: {fluid}",
        )

        liquid_volume = group[
            "liquid_specific_volume_m3_kg"
        ].to_numpy(dtype=float)

        vapour_volume = group[
            "vapour_specific_volume_m3_kg"
        ].to_numpy(dtype=float)

        latent_heat = (
            group["latent_heat_kJ_kg"].to_numpy(dtype=float) * 1000.0
        )

        require(
            np.allclose(np.diff(temperature), 1.0, atol=1e-10, rtol=0),
            f"Nonuniform temperature grid: {fluid}",
        )

        require(np.all(pressure > 0), "Non-positive pressure.")
        require(np.all(np.diff(pressure) > 0), "Non-monotonic pressure.")
        require(np.all(latent_heat > 0), "Non-positive latent heat.")
        require(np.all(liquid_volume > 0), "Non-positive liquid volume.")
        require(np.all(vapour_volume > liquid_volume), "Invalid phase volumes.")

        delta_t = 1.0
        interior = slice(2, -2)

        numerical_derivative = (
            pressure[:-4]
            - 8.0 * pressure[1:-3]
            + 8.0 * pressure[3:-1]
            - pressure[4:]
        ) / (12.0 * delta_t)

        central_three_point = (
            pressure[3:-1] - pressure[1:-3]
        ) / (2.0 * delta_t)

        delta_v = (
            vapour_volume[interior] - liquid_volume[interior]
        )

        clapeyron_derivative = (
            latent_heat[interior]
            / (temperature[interior] * delta_v)
        )

        require(np.all(numerical_derivative > 0), "Invalid five-point slope.")
        require(np.all(central_three_point > 0), "Invalid three-point slope.")
        require(np.all(clapeyron_derivative > 0), "Invalid Clapeyron slope.")

        absolute_error = np.abs(
            numerical_derivative - clapeyron_derivative
        )

        relative_error = absolute_error / np.abs(clapeyron_derivative)

        three_point_error = (
            np.abs(central_three_point - clapeyron_derivative)
            / np.abs(clapeyron_derivative)
        )

        require(np.isfinite(relative_error).all(), "Non-finite errors.")
        require(np.isfinite(three_point_error).all(), "Non-finite errors.")

        max_index = int(np.argmax(relative_error))

        comparison = pd.DataFrame({
            "fluid": fluid,
            "temperature_C": group["temperature_C"].to_numpy()[interior],
            "temperature_K": temperature[interior],
            "saturation_pressure_Pa": pressure[interior],
            "latent_heat_J_kg": latent_heat[interior],
            "phase_volume_difference_m3_kg": delta_v,
            "dp_dT_three_point_Pa_K": central_three_point,
            "dp_dT_five_point_Pa_K": numerical_derivative,
            "dp_dT_clapeyron_Pa_K": clapeyron_derivative,
            "absolute_error_Pa_K": absolute_error,
            "relative_error_five_point": relative_error,
            "relative_error_three_point": three_point_error,
        })

        require(len(comparison) == 107, "Incorrect interior count.")

        verification_frames.append(comparison)

        summary_records.append({
            "fluid": fluid,
            "comparison_states": len(comparison),
            "minimum_temperature_C": float(comparison["temperature_C"].min()),
            "maximum_temperature_C": float(comparison["temperature_C"].max()),
            "mean_relative_error": float(np.mean(relative_error)),
            "median_relative_error": float(np.median(relative_error)),
            "maximum_relative_error": float(np.max(relative_error)),
            "p95_relative_error": float(np.percentile(relative_error, 95)),
            "rmse_Pa_K": float(np.sqrt(np.mean(absolute_error**2))),
            "maximum_error_temperature_C": float(
                comparison.iloc[max_index]["temperature_C"]
            ),
            "three_point_mean_relative_error": float(np.mean(three_point_error)),
            "five_point_mean_relative_error": float(np.mean(relative_error)),
            "tolerance_exceedances": int(
                np.sum(relative_error >= MAX_RELATIVE_ERROR)
            ),
        })

        evaporation = group.loc[group["temperature_C"] == 60.0].iloc[0]
        condensation = group.loc[group["temperature_C"] == 125.0].iloc[0]

        screening_records.append({
            "fluid": fluid,
            "evaporation_temperature_C": 60.0,
            "condensation_temperature_C": 125.0,
            "temperature_lift_K": 65.0,
            "pressure_ratio": float(
                condensation["saturation_pressure_Pa"]
                / evaporation["saturation_pressure_Pa"]
            ),
            "latent_heat_reduction_percent": float(
                100.0
                * (
                    evaporation["latent_heat_kJ_kg"]
                    - condensation["latent_heat_kJ_kg"]
                )
                / evaporation["latent_heat_kJ_kg"]
            ),
            "saturated_volumetric_indicator_kJ_m3": float(
                evaporation["vapour_density_kg_m3"]
                * evaporation["latent_heat_kJ_kg"]
            ),
            "critical_temperature_margin_K": float(
                condensation["critical_temperature_margin_K"]
            ),
            "vapour_specific_volume_60C_m3_kg": float(
                evaporation["vapour_specific_volume_m3_kg"]
            ),
        })

    verification = pd.concat(verification_frames, ignore_index=True)
    summary = pd.DataFrame(summary_records)
    screening = pd.DataFrame(screening_records)

    require(len(verification) == 321, "Incorrect comparison count.")
    require(
        not verification.duplicated(["fluid", "temperature_C"]).any(),
        "Duplicate comparison states.",
    )

    require(
        int(summary["tolerance_exceedances"].sum()) == 0,
        "Clapeyron consistency tolerance exceeded.",
    )

    return {
        "clapeyron_verification.csv": verification,
        "clapeyron_summary.csv": summary,
        "refrigerant_screening.csv": screening,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--input",
        type=Path,
        default=ROOT / "outputs/thermodynamics/saturation_properties.csv",
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "outputs/thermodynamics",
    )

    args = parser.parse_args()
    frames = calculate_verification(pd.read_csv(args.input))

    args.output_dir.mkdir(parents=True, exist_ok=True)

    for name, frame in frames.items():
        save_csv(args.output_dir / name, frame)

    summary = frames["clapeyron_summary.csv"]
    verification = frames["clapeyron_verification.csv"]

    print(summary.to_string(index=False))
    print("Comparison states:", len(verification))
    print("Maximum relative error:", verification["relative_error_five_point"].max())
    print("Tolerance exceedances:", summary["tolerance_exceedances"].sum())
    print("Clapeyron consistency: PASS")


if __name__ == "__main__":
    main()

'''Verify the numerical and graphical outputs of HP-01.'''

import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.image import imread


EXPECTED_ROWS = {
    "saturation_properties.csv": 333,
    "clapeyron_verification.csv": 321,
    "clapeyron_summary.csv": 3,
    "refrigerant_screening.csv": 3,
    "grid_convergence_details.csv": 3708,
    "grid_convergence_summary.csv": 36,
    "observed_convergence_orders.csv": 30,
    "signed_error_diagnostics.csv": 36,
}

FLUIDS = {
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
}

FIGURES = (
    "figure_01_saturation_pressure",
    "figure_02_latent_heat",
    "figure_03_saturated_densities",
    "figure_04_clapeyron_consistency",
    "figure_05_grid_convergence",
    "figure_06_observed_order",
)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def verify_datasets(directory):
    datasets = {}

    for name, rows in EXPECTED_ROWS.items():
        path = directory / name

        require(path.is_file(), f"Missing dataset: {name}")

        frame = pd.read_csv(path)

        require(len(frame) == rows, f"Unexpected row count: {name}")

        require(not frame.empty, f"Empty dataset: {name}")

        require(
            "fluid" in frame.columns,
            f"Missing fluid column: {name}",
        )

        require(
            set(frame["fluid"]) == FLUIDS,
            f"Unexpected fluid inventory: {name}",
        )

        require(
            not frame.duplicated().any(),
            f"Duplicate rows: {name}",
        )

        datasets[name] = frame

        print(f"DATASET PASS | {name} | {len(frame)} rows")

    saturation = datasets["saturation_properties.csv"]

    require(len(saturation.columns) == 19, "Invalid saturation schema.")

    require(not saturation.isna().any().any(), "Missing saturation values.")

    numeric = saturation.select_dtypes(include="number")

    require(
        np.isfinite(numeric.to_numpy()).all(),
        "Non-finite saturation values.",
    )

    for fluid, group in saturation.groupby("fluid"):

        group = group.sort_values("temperature_C")

        require(
            np.array_equal(
                group["temperature_C"].to_numpy(),
                np.arange(30, 141),
            ),
            f"Invalid temperature grid: {fluid}",
        )

        require(
            (np.diff(group["saturation_pressure_Pa"]) > 0).all(),
            f"Non-monotonic saturation pressure: {fluid}",
        )

        require(
            (group["latent_heat_kJ_kg"] > 0).all(),
            f"Invalid latent heat: {fluid}",
        )

        require(
            (
                group["liquid_density_kg_m3"]
                > group["vapour_density_kg_m3"]
            ).all(),
            f"Invalid phase-density ordering: {fluid}",
        )

    clapeyron = datasets["clapeyron_verification.csv"]

    errors = clapeyron["relative_error_five_point"].to_numpy()

    require(np.isfinite(errors).all(), "Non-finite Clapeyron errors.")

    require((errors >= 0).all(), "Negative absolute relative error.")

    require(
        float(errors.max()) < 1e-4,
        "Clapeyron acceptance threshold exceeded.",
    )

    print("Maximum five-point relative error:", float(errors.max()))
    print("Mean five-point relative error:", float(errors.mean()))

    print("Numerical datasets: 8/8")
    print("Saturation physical consistency: PASS")
    print("Clapeyron numerical consistency: PASS")


def verify_figures(directory):

    count = 0

    for stem in FIGURES:

        png = directory / f"{stem}.png"

        svg = directory / f"{stem}.svg"

        require(png.is_file(), f"Missing PNG: {stem}")
        require(svg.is_file(), f"Missing SVG: {stem}")

        with png.open("rb") as stream:
            require(
                stream.read(8) == b"\x89PNG\r\n\x1a\n",
                f"Invalid PNG signature: {stem}",
            )

        pixels = imread(png)

        require(
            pixels.ndim in (2, 3),
            f"Invalid image dimensions: {stem}",
        )

        require(
            min(pixels.shape[:2]) >= 600,
            f"Insufficient image resolution: {stem}",
        )

        require(
            np.isfinite(pixels).all(),
            f"Non-finite image values: {stem}",
        )

        require(
            float(np.ptp(pixels)) > 0,
            f"Uniform image: {stem}",
        )

        del pixels

        tree = ET.parse(svg)

        require(
            tree.getroot().tag.endswith("}svg"),
            f"Invalid SVG root: {stem}",
        )

        require(
            len(list(tree.getroot().iter())) > 10,
            f"Incomplete SVG content: {stem}",
        )

        count += 2

        print("FIGURE PASS |", stem)

    require(count == 12, "Unexpected figure count.")

    print("Graphical artifacts: 12/12")


def main():

    parser = argparse.ArgumentParser(
        description="Verify generated thermodynamic research outputs."
    )

    parser.add_argument(
        "--data-dir",
        type=Path,
        default=Path("outputs/thermodynamics"),
    )

    parser.add_argument(
        "--figure-dir",
        type=Path,
        default=Path("outputs/thermodynamics/figures"),
    )

    args = parser.parse_args()

    verify_datasets(args.data_dir)

    verify_figures(args.figure_dir)

    print("PUBLIC SCIENTIFIC OUTPUT VERIFICATION: PASS")


if __name__ == "__main__":
    main()

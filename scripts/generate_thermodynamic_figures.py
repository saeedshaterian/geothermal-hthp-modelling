"""Generate thermodynamic and numerical verification figures.

All plots are derived from reproducible public CSV datasets.
No historical private files are required.
"""

import argparse
from io import BytesIO
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]

FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")
COLORS = ("#0072B2", "#009E73", "#D55E00")
MARKERS = ("o", "s", "^")

STEPS = np.array([2, 1, 0.5, 0.25, 0.125, 0.0625])

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "axes.labelsize": 11,
    "axes.titlesize": 11,
    "axes.linewidth": 0.8,
    "legend.fontsize": 9,
    "lines.linewidth": 1.8,
    "svg.fonttype": "none",
    "svg.hashsalt": "geothermal-hthp-public-figures",
    "savefig.facecolor": "white",
    "axes.facecolor": "white",
})


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def load_data(folder, name, rows, columns, keys):
    frame = pd.read_csv(folder / name)

    require(len(frame) == rows, f"Unexpected row count: {name}")
    require(set(columns).issubset(frame.columns), f"Invalid schema: {name}")
    require(not frame.duplicated(keys).any(), f"Duplicate keys: {name}")
    require(set(frame["fluid"]) == set(FLUIDS), f"Invalid fluids: {name}")

    for column in columns:
        require(not frame[column].isna().any(), f"Missing values: {column}")

        if pd.api.types.is_numeric_dtype(frame[column]):
            require(
                np.isfinite(frame[column].to_numpy(dtype=float)).all(),
                f"Non-finite values: {column}",
            )

    return frame


def decorate(ax, title, xlabel, ylabel):
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.grid(True, which="both", linestyle=":", alpha=0.25)
    ax.legend(loc="best", frameon=False)


def save_figure(fig, output, stem, dpi):
    for extension in ("png", "svg"):
        buffer = BytesIO()

        metadata = (
            {"Software": "geothermal-hthp-modelling"}
            if extension == "png"
            else {"Creator": "geothermal-hthp-modelling", "Date": None}
        )

        fig.savefig(
            buffer,
            format=extension,
            dpi=dpi,
            facecolor="white",
            metadata=metadata,
        )

        path = output / f"{stem}.{extension}"
        payload = buffer.getvalue()

        if path.exists():
            require(
                path.read_bytes() == payload,
                f"Existing figure differs: {path}. Use a new output directory.",
            )
            print("PRESERVED |", path.name)
        else:
            with path.open("xb") as stream:
                stream.write(payload)
            print("CREATED |", path.name)

    plt.close(fig)


def saturation_figures(data, output):
    temperature = "Temperature (°C)"

    fig, axes = plt.subplots(
        1, 2, figsize=(11.6, 5.9), layout="constrained"
    )

    for fluid, color in zip(FLUIDS, COLORS, strict=True):
        group = data[data["fluid"] == fluid].sort_values("temperature_C")

        x = group["temperature_C"].to_numpy()

        require(np.array_equal(x, np.arange(30, 141)), "Incomplete grid.")

        axes[0].plot(
            x, group["saturation_pressure_bar"], color=color, label=fluid
        )

        axes[1].plot(
            x, group["reduced_pressure"], color=color, label=fluid
        )

    decorate(
        axes[0], "(a) Absolute saturation pressure",
        temperature, "Saturation pressure (bar)",
    )

    decorate(
        axes[1], "(b) Reduced saturation pressure",
        temperature, "Reduced pressure (-)",
    )

    fig.suptitle("Refrigerant saturation pressure", fontweight="bold")

    save_figure(fig, output, "figure_01_saturation_pressure", 600)

    fig, axes = plt.subplots(
        1, 2, figsize=(11.6, 5.9), layout="constrained"
    )

    for fluid, color in zip(FLUIDS, COLORS, strict=True):
        group = data[data["fluid"] == fluid].sort_values("temperature_C")

        x = group["temperature_C"].to_numpy()
        y = group["latent_heat_kJ_kg"].to_numpy()

        reference = y[x == 60]

        require(len(reference) == 1, "Missing reference temperature.")
        require(reference[0] > 0, "Invalid reference latent heat.")

        axes[0].plot(x, y, color=color, label=fluid)
        axes[1].plot(x, y / reference[0], color=color, label=fluid)

    axes[1].axhline(1, color="#666666", linestyle="--", linewidth=1)

    decorate(
        axes[0], "(a) Absolute latent heat",
        temperature, "Latent heat (kJ/kg)",
    )

    decorate(
        axes[1], "(b) Normalised latent heat",
        temperature, "Latent heat / latent heat at 60 °C (-)",
    )

    fig.suptitle("Refrigerant latent heat of vaporisation", fontweight="bold")

    save_figure(fig, output, "figure_02_latent_heat", 600)

    fig, axes = plt.subplots(
        1, 2, figsize=(11.6, 5.9), layout="constrained"
    )

    for fluid, color in zip(FLUIDS, COLORS, strict=True):
        group = data[data["fluid"] == fluid].sort_values("temperature_C")

        x = group["temperature_C"].to_numpy()

        axes[0].plot(
            x, group["liquid_density_kg_m3"], color=color, label=fluid
        )

        axes[1].plot(
            x, group["vapour_density_kg_m3"], color=color, label=fluid
        )

    decorate(
        axes[0], "(a) Saturated liquid",
        temperature, "Liquid density (kg/m³)",
    )

    decorate(
        axes[1], "(b) Saturated vapour",
        temperature, "Vapour density (kg/m³)",
    )

    fig.suptitle("Saturated refrigerant densities", fontweight="bold")

    save_figure(fig, output, "figure_03_saturated_densities", 600)


def clapeyron_figure(data, output):
    fig, axes = plt.subplots(
        1, 2, figsize=(11.6, 5.9), layout="constrained"
    )

    methods = (
        ("relative_error_three_point", "(a) Three-point method"),
        ("relative_error_five_point", "(b) Five-point method"),
    )

    masked = 0

    for ax, (column, title) in zip(axes, methods, strict=True):
        for fluid, color in zip(FLUIDS, COLORS, strict=True):
            group = data[data["fluid"] == fluid].sort_values("temperature_C")

            x = group["temperature_C"].to_numpy()
            y = group[column].to_numpy(dtype=float)

            require(np.array_equal(x, np.arange(32, 139)), "Incomplete grid.")
            require((y >= 0).all(), "Negative absolute relative error.")

            masked += int(np.count_nonzero(y == 0))

            ax.semilogy(
                x,
                np.where(y > 0, y, np.nan),
                color=color,
                label=fluid,
            )

        decorate(
            ax, title, "Temperature (°C)", "Absolute relative error (-)"
        )

    fig.suptitle("Numerical consistency with the Clapeyron relation",
                 fontweight="bold")

    print("Zero errors masked for logarithmic plotting:", masked)

    save_figure(fig, output, "figure_04_clapeyron_consistency", 600)


def convergence_figures(summary, orders, output):
    fig, axes = plt.subplots(
        1, 3, figsize=(12, 4.8), sharey=True, layout="constrained"
    )

    for index, (ax, fluid) in enumerate(zip(axes, FLUIDS, strict=True)):
        for method, label, color, marker, power in (
            ("three_point", "Three-point", "#0072B2", "o", 2),
            ("five_point", "Five-point", "#D55E00", "s", 4),
        ):
            group = summary[
                (summary["fluid"] == fluid)
                & (summary["method"] == method)
            ].sort_values("step_K", ascending=False)

            x = group["step_K"].to_numpy()
            y = group["rms_relative_error"].to_numpy()

            require(np.array_equal(x, STEPS), "Unexpected step sequence.")
            require((y > 0).all(), "Non-positive RMS error.")

            ax.loglog(
                x, y, color=color, marker=marker,
                markersize=4.5, label=label,
            )

            reference = y[0] * (x / x[0])**power

            ax.loglog(
                x, reference, color=color, linestyle="--",
                linewidth=1, alpha=0.7,
                label=f"Reference slope {power}",
            )

        ax.set_title(
            f"({chr(97 + index)}) {fluid}", loc="left", fontweight="bold"
        )

        ax.set_xlabel("Temperature step, h (K)")
        ax.set_xticks(STEPS)

        ax.set_xticklabels(
            ["2", "1", "0.5", "0.25", "0.125", "0.0625"], rotation=35
        )

        ax.set_xlim(0.05, 2.5)
        ax.set_ylim(3e-14, 8e-4)
        ax.grid(True, which="both", linestyle=":", alpha=0.25)
        ax.legend(loc="upper left", frameon=False)

    axes[0].set_ylabel("RMS relative derivative error")

    fig.suptitle(
        "Numerical convergence of saturation-pressure derivatives",
        fontsize=13, fontweight="bold",
    )

    save_figure(fig, output, "figure_05_grid_convergence", 300)

    fig, axes = plt.subplots(
        1, 2, figsize=(10.5, 4.8), sharey=True, layout="constrained"
    )

    for ax, method, theoretical, label in (
        (axes[0], "three_point", 2, "(a) Three-point method"),
        (axes[1], "five_point", 4, "(b) Five-point method"),
    ):
        for fluid, color, marker in zip(FLUIDS, COLORS, MARKERS, strict=True):
            group = orders[
                (orders["fluid"] == fluid)
                & (orders["method"] == method)
            ].sort_values("fine_step_K", ascending=False)

            x = group["fine_step_K"].to_numpy()
            y = group["observed_order_rms"].to_numpy()

            require(np.array_equal(x, STEPS[1:]), "Unexpected order grid.")

            ax.semilogx(
                x, y, color=color, marker=marker,
                markersize=5, label=fluid,
            )

        ax.axhline(
            theoretical, color="#555555", linestyle="--",
            linewidth=1.2, label=f"Theoretical order = {theoretical}",
        )

        ax.set_title(label, loc="left", fontweight="bold")
        ax.set_xlabel("Fine temperature step (K)")
        ax.set_xticks(STEPS[1:])

        ax.set_xticklabels(
            ["1", "0.5", "0.25", "0.125", "0.0625"], rotation=30
        )

        ax.set_xlim(0.05, 1.25)
        ax.set_ylim(1.5, 4.5)
        ax.grid(True, linestyle=":", alpha=0.3)
        ax.legend(loc="best", frameon=False)

    axes[0].set_ylabel("Observed convergence order")

    fig.suptitle(
        "Observed finite-difference convergence orders",
        fontsize=13, fontweight="bold",
    )

    save_figure(fig, output, "figure_06_observed_order", 300)


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--input-dir", type=Path,
        default=ROOT / "outputs/thermodynamics",
    )

    parser.add_argument(
        "--output-dir", type=Path,
        default=ROOT / "outputs/thermodynamics/figures",
    )

    args = parser.parse_args()

    saturation = load_data(
        args.input_dir, "saturation_properties.csv", 333,
        [
            "fluid", "temperature_C", "saturation_pressure_bar",
            "reduced_pressure", "latent_heat_kJ_kg",
            "liquid_density_kg_m3", "vapour_density_kg_m3",
        ],
        ["fluid", "temperature_C"],
    )

    clapeyron = load_data(
        args.input_dir, "clapeyron_verification.csv", 321,
        [
            "fluid", "temperature_C", "relative_error_three_point",
            "relative_error_five_point",
        ],
        ["fluid", "temperature_C"],
    )

    summary = load_data(
        args.input_dir, "grid_convergence_summary.csv", 36,
        ["fluid", "method", "step_K", "rms_relative_error"],
        ["fluid", "method", "step_K"],
    )

    orders = load_data(
        args.input_dir, "observed_convergence_orders.csv", 30,
        ["fluid", "method", "fine_step_K", "observed_order_rms"],
        ["fluid", "method", "fine_step_K"],
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)

    saturation_figures(saturation, args.output_dir)
    clapeyron_figure(clapeyron, args.output_dir)
    convergence_figures(summary, orders, args.output_dir)

    print("Scientific figures: 6")
    print("Expected figure artifacts: 12")
    print("Figure generation: PASS")


if __name__ == "__main__":
    main()

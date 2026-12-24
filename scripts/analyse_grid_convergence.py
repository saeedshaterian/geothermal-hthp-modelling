'''Numerical grid convergence of saturation pressure derivatives.

Compare second-order and fourth-order central finite differences
with the thermodynamic Clapeyron slope. The study assesses numerical
consistency and does not constitute experimental validation.
'''

import argparse
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from geothermal_hthp.thermodynamics import saturation

STEPS = (2.0, 1.0, 0.5, 0.25, 0.125, 0.0625)
TEMPERATURES = tuple(range(34, 137))
METHODS = {"three_point": 2, "five_point": 4}
FLUIDS = saturation.SUPPORTED_FLUIDS


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def save_csv(path, frame):
    require(not frame.empty, "Empty scientific dataset.")
    require(not frame.isna().any().any(), "Missing values.")

    numerical = frame.select_dtypes(include="number")

    require(
        np.isfinite(numerical.to_numpy(dtype=float)).all(),
        "Non-finite scientific values.",
    )

    payload = frame.to_csv(
        index=False,
        float_format="%.17g",
        lineterminator="\n",
    ).encode("utf-8")

    if path.exists():
        require(
            path.read_bytes() == payload,
            f"Existing output differs: {path}",
        )
        print("PRESERVED |", path.name)
    else:
        with path.open("xb") as stream:
            stream.write(payload)
        print("CREATED |", path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--clapeyron-input",
        type=Path,
        default=Path("outputs/thermodynamics/clapeyron_verification.csv"),
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/thermodynamics"),
    )

    args = parser.parse_args()

    CLAPEYRON = args.clapeyron_input

    expected_comparisons = (
        len(FLUIDS) * len(STEPS) * len(TEMPERATURES) * len(METHODS)
    )

    require(expected_comparisons == 3708, "Unexpected study design.")

    @lru_cache(maxsize=None)
    def state(fluid, temperature_c):

        require(
            30.0 <= temperature_c <= 140.0,
            f"Temperature outside study domain: {temperature_c}",
        )

        return saturation.saturation_state(
            fluid,
            float(temperature_c) + 273.15,
        )


    def pressure(fluid, temperature_c):

        return state(
            fluid,
            temperature_c,
        ).pressure_pa


    def derivative_three(fluid, temperature_c, h):

        p_plus = pressure(fluid, temperature_c + h)
        p_minus = pressure(fluid, temperature_c - h)

        return (p_plus - p_minus) / (2.0 * h)


    def derivative_five(fluid, temperature_c, h):

        p_m2 = pressure(fluid, temperature_c - 2.0 * h)
        p_m1 = pressure(fluid, temperature_c - h)
        p_p1 = pressure(fluid, temperature_c + h)
        p_p2 = pressure(fluid, temperature_c + 2.0 * h)

        return (
            p_m2
            - 8.0 * p_m1
            + 8.0 * p_p1
            - p_p2
        ) / (12.0 * h)


    print("\n=== NUMERICAL DIFFERENTIATION ===")

    records = []

    for fluid in FLUIDS:

        print("\nFLUID |", fluid)

        for h in STEPS:

            for temperature_c in TEMPERATURES:

                reference = state(
                    fluid,
                    temperature_c,
                ).clapeyron_slope_pa_k

                require(
                    math.isfinite(reference) and reference > 0,
                    "Invalid Clapeyron reference.",
                )

                estimates = {
                    "three_point": derivative_three(
                        fluid, temperature_c, h
                    ),
                    "five_point": derivative_five(
                        fluid, temperature_c, h
                    ),
                }

                for method, estimate in estimates.items():

                    require(
                        math.isfinite(estimate) and estimate > 0,
                        "Invalid numerical derivative.",
                    )

                    signed_error = estimate - reference

                    relative = signed_error / reference

                    records.append({
                        "fluid": fluid,
                        "temperature_C": temperature_c,
                        "temperature_K": temperature_c + 273.15,
                        "step_K": h,
                        "method": method,
                        "theoretical_order": METHODS[method],
                        "reference_Pa_K": reference,
                        "numerical_Pa_K": estimate,
                        "signed_error_Pa_K": signed_error,
                        "absolute_error_Pa_K": abs(signed_error),
                        "signed_relative_error": relative,
                        "absolute_relative_error": abs(relative),
                    })

            print(
                f"CALCULATED | h={h:8.4f} K | "
                f"{len(TEMPERATURES) * 2} derivatives"
            )

    details = pd.DataFrame(records)

    require(
        len(details) == expected_comparisons,
        "Incomplete numerical comparison.",
    )

    require(
        not details.duplicated([
            "fluid",
            "temperature_C",
            "step_K",
            "method",
        ]).any(),
        "Duplicate derivative records.",
    )

    print("\n=== NUMERICAL DATASET ===")
    print("Derivative comparisons:", len(details))
    print("Unique saturation evaluations:", state.cache_info().misses)
    print("Cached state reuses:", state.cache_info().hits)
    print("Duplicate records: 0")


    print("\n=== HISTORICAL ONE-KELVIN COMPARISON ===")

    historical = pd.read_csv(CLAPEYRON)

    historical = historical[
        historical["temperature_C"].between(34, 136)
    ].copy()

    require(
        len(historical) == 309,
        "Unexpected historical overlap.",
    )

    historical_checks = 0

    for method, column in [
        ("three_point", "dp_dT_three_point_Pa_K"),
        ("five_point", "dp_dT_five_point_Pa_K"),
    ]:

        current = details[
            (details["step_K"] == 1.0)
            & (details["method"] == method)
        ]

        merged = current.merge(
            historical[
                ["fluid", "temperature_C", column]
            ],
            on=["fluid", "temperature_C"],
            validate="one_to_one",
        )

        require(
            len(merged) == 309,
            "Historical comparison incomplete.",
        )

        calculated = merged["numerical_Pa_K"].to_numpy()
        reference = merged[column].to_numpy()

        require(
            np.allclose(
                calculated,
                reference,
                rtol=1e-9,
                atol=1e-7,
            ),
            f"Historical derivative mismatch: {method}",
        )

        historical_checks += len(merged)

        maximum_difference = float(
            np.max(np.abs(calculated - reference))
        )

        print(
            f"PASS | {method:12s} | "
            f"{len(merged)} states | "
            f"max difference={maximum_difference:.6e} Pa/K"
        )

    print("Historical comparisons:", historical_checks)


    print("\n=== GRID CONVERGENCE STATISTICS ===")

    summary_rows = []

    for fluid in FLUIDS:

        for method in METHODS:

            print("\n", fluid, "|", method)

            print(
                f"{'Step K':>10s} "
                f"{'Mean error':>16s} "
                f"{'RMS error':>16s} "
                f"{'Max error':>16s}"
            )

            for h in STEPS:

                subset = details[
                    (details["fluid"] == fluid)
                    & (details["method"] == method)
                    & (details["step_K"] == h)
                ]

                require(
                    len(subset) == 103,
                    "Incomplete temperature grid.",
                )

                error = subset[
                    "absolute_relative_error"
                ].to_numpy(dtype=float)

                mean = float(np.mean(error))
                rms = float(np.sqrt(np.mean(error ** 2)))
                maximum = float(np.max(error))
                median = float(np.median(error))
                p95 = float(np.percentile(error, 95))

                require(
                    mean > 0 and rms > 0,
                    "Undefined convergence statistics.",
                )

                max_index = int(np.argmax(error))

                max_temperature = int(
                    subset.iloc[max_index]["temperature_C"]
                )

                summary_rows.append({
                    "fluid": fluid,
                    "method": method,
                    "step_K": h,
                    "states": len(subset),
                    "theoretical_order": METHODS[method],
                    "mean_relative_error": mean,
                    "rms_relative_error": rms,
                    "median_relative_error": median,
                    "p95_relative_error": p95,
                    "max_relative_error": maximum,
                    "max_error_temperature_C": max_temperature,
                    "exact_zero_count": int(
                        np.count_nonzero(error == 0)
                    ),
                })

                print(
                    f"{h:10.4f} "
                    f"{mean:16.8e} "
                    f"{rms:16.8e} "
                    f"{maximum:16.8e}"
                )

    summary = pd.DataFrame(summary_rows)

    require(len(summary) == 36, "Unexpected summary size.")

    print("\n=== OBSERVED CONVERGENCE ORDERS ===")

    order_rows = []

    for fluid in FLUIDS:

        for method, theoretical in METHODS.items():

            subset = summary[
                (summary["fluid"] == fluid)
                & (summary["method"] == method)
            ].set_index("step_K")

            print("\n", fluid, "|", method)
            print("Theoretical order:", theoretical)

            for coarse, fine in zip(
                STEPS[:-1],
                STEPS[1:],
                strict=True,
            ):

                coarse_rms = float(
                    subset.loc[coarse, "rms_relative_error"]
                )

                fine_rms = float(
                    subset.loc[fine, "rms_relative_error"]
                )

                coarse_mean = float(
                    subset.loc[coarse, "mean_relative_error"]
                )

                fine_mean = float(
                    subset.loc[fine, "mean_relative_error"]
                )

                rms_ratio = coarse_rms / fine_rms

                mean_ratio = coarse_mean / fine_mean

                p_rms = math.log(rms_ratio) / math.log(coarse / fine)

                p_mean = math.log(mean_ratio) / math.log(coarse / fine)

                require(
                    math.isfinite(p_rms) and math.isfinite(p_mean),
                    "Non-finite observed order.",
                )

                classification = (
                    "decreasing"
                    if rms_ratio > 1
                    else "non_decreasing"
                )

                order_rows.append({
                    "fluid": fluid,
                    "method": method,
                    "coarse_step_K": coarse,
                    "fine_step_K": fine,
                    "theoretical_order": theoretical,
                    "observed_order_rms": p_rms,
                    "observed_order_mean": p_mean,
                    "rms_reduction_factor": rms_ratio,
                    "mean_reduction_factor": mean_ratio,
                    "rms_error_trend": classification,
                    "absolute_order_difference": abs(
                        p_rms - theoretical
                    ),
                })

                print(
                    f"{coarse:7.4f} -> {fine:7.4f} K | "
                    f"p_RMS={p_rms:8.4f} | "
                    f"p_mean={p_mean:8.4f} | "
                    f"factor={rms_ratio:10.4f}"
                )

    orders = pd.DataFrame(order_rows)

    require(
        len(orders) == 30,
        "Unexpected convergence order count.",
    )

    print("\n=== SIGNED ERROR DIAGNOSTICS ===")

    diagnostics_rows = []

    for fluid in FLUIDS:

        for method in METHODS:

            for h in STEPS:

                subset = details[
                    (details["fluid"] == fluid)
                    & (details["method"] == method)
                    & (details["step_K"] == h)
                ].sort_values("temperature_C")

                temperatures = subset[
                    "temperature_C"
                ].to_numpy(dtype=float)

                signed = subset[
                    "signed_relative_error"
                ].to_numpy(dtype=float)

                minimum_index = int(
                    np.argmin(np.abs(signed))
                )

                crossings = []

                for index in range(len(signed) - 1):

                    a = signed[index]
                    b = signed[index + 1]

                    if a * b < 0:

                        left = temperatures[index]
                        right = temperatures[index + 1]

                        estimate = left - a * (
                            right - left
                        ) / (b - a)

                        crossings.append(float(estimate))

                exact_temperatures = temperatures[
                    signed == 0
                ].tolist()

                diagnostics_rows.append({
                    "fluid": fluid,
                    "method": method,
                    "step_K": h,
                    "minimum_abs_error_temperature_C": float(
                        temperatures[minimum_index]
                    ),
                    "minimum_absolute_relative_error": float(
                        abs(signed[minimum_index])
                    ),
                    "positive_errors": int(np.sum(signed > 0)),
                    "negative_errors": int(np.sum(signed < 0)),
                    "exact_zero_errors": len(exact_temperatures),
                    "sign_change_count": len(crossings),
                    "estimated_crossings_C": json.dumps(
                        crossings,
                        separators=(",", ":"),
                    ),
                    "exact_zero_temperatures_C": json.dumps(
                        exact_temperatures,
                        separators=(",", ":"),
                    ),
                })

                if h == 1.0:

                    print(
                        f"{fluid:15s} | {method:12s} | "
                        f"minimum at {temperatures[minimum_index]:.1f} C | "
                        f"sign changes={len(crossings)}"
                    )

                    if crossings:

                        print(
                            "Estimated crossing temperatures C:",
                            [round(value, 6) for value in crossings],
                        )

    diagnostics = pd.DataFrame(diagnostics_rows)

    require(
        len(diagnostics) == 36,
        "Unexpected diagnostic row count.",
    )

    print("\n=== MINIMUM RMS ERROR BY METHOD ===")

    best_results = []

    for fluid in FLUIDS:

        for method in METHODS:

            subset = summary[
                (summary["fluid"] == fluid)
                & (summary["method"] == method)
            ]

            best = subset.loc[
                subset["rms_relative_error"].idxmin()
            ]

            best_record = {
                "fluid": fluid,
                "method": method,
                "step_K": float(best["step_K"]),
                "rms_relative_error": float(
                    best["rms_relative_error"]
                ),
            }

            best_results.append(best_record)

            print(
                f"{fluid:15s} | {method:12s} | "
                f"h={best_record['step_K']:.4f} K | "
                f"RMS={best_record['rms_relative_error']:.8e}"
            )


    args.output_dir.mkdir(parents=True, exist_ok=True)

    frames = {
        "grid_convergence_details.csv": details,
        "grid_convergence_summary.csv": summary,
        "observed_convergence_orders.csv": orders,
        "signed_error_diagnostics.csv": diagnostics,
    }

    for name, frame in frames.items():
        save_csv(args.output_dir / name, frame)

    require(historical_checks == 618, "Incomplete one-kelvin comparison.")

    print("\n=== FINAL SCIENTIFIC SUMMARY ===")
    print("Derivative comparisons:", len(details))
    print("One-kelvin comparisons:", historical_checks)
    print("Convergence statistics:", len(summary))
    print("Observed orders:", len(orders))
    print("Signed diagnostics:", len(diagnostics))
    print("Numerical convergence calculation: PASS")


if __name__ == "__main__":
    main()

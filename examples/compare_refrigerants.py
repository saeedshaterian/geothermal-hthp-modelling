"""Compare three refrigerants at two suction superheats for a 500 kW load.

Run with Python from a checkout containing src/ or an installed package.
The phase threshold is a suction superheat, not a discharge temperature.
"""

import sys
from pathlib import Path

import CoolProp


def main():
    source = Path(__file__).resolve().parents[1] / "src"
    if (source / "geothermal_hthp").is_dir():
        sys.path.insert(0, str(source))

    from geothermal_hthp.heat_pumps.batch_solver import iter_batch_results
    from geothermal_hthp.heat_pumps.comparison import (
        ComparisonDesign,
        common_status,
        compare_operating_point,
        group_operating_points,
    )
    from geothermal_hthp.heat_pumps.parametric_grid import ParametricGridDesign
    from geothermal_hthp.heat_pumps.screening import iter_screened_results

    grid = ParametricGridDesign(
        fluids=("R1233zd(E)", "R1336mzz(Z)", "R245fa"),
        evaporation_temperatures_C=(60.0,),
        condensation_temperatures_C=(125.0,),
        compressor_efficiencies=(0.75,),
        superheat_values_K=(10.0, 15.0),
        subcooling_values_K=(5.0,),
        heating_capacity_kW=500.0,
        source_temperature_C=80.0,
        industrial_temperature_C=120.0,
        source_approach_K=5.0,
        delivery_approach_K=5.0,
        motor_efficiency=0.95,
    )
    print(f"CoolProp {CoolProp.__version__} | 500 kW heating | source 80 C | delivery 120 C")
    print("Evaporation 60 C | condensation 125 C | source-limited superheat 15 K")
    groups = group_operating_points(iter_screened_results(iter_batch_results(grid)))
    if len(groups) != 2:
        raise RuntimeError("Expected two operating points.")
    for group in groups.values():
        status = common_status(group)
        if not status["complete"]:
            raise RuntimeError("Incomplete refrigerant group.")
        sh = group[grid.fluids[0]]["superheat_K"]
        print(f"\nSuction superheat {sh:g} K")
        print("Fluid          Vapour outlet   Screen     COP   Power (kW)")
        for fluid in grid.fluids:
            row = group[fluid]
            if row["calculation_status"] != "COMPLETED":
                raise RuntimeError(f"Cycle calculation failed for {fluid}")
            passed = row["integrated_screen_pass"]
            vapour = "yes" if row["actual_vapour_endpoint"] else "no"
            perf = (
                f"{row['COP_electric']:7.4f}   {row['compressor_electric_power_kW']:9.3f}"
                if passed
                else "      -           -"
            )
            print(f"{fluid:14} {vapour:15} {'pass' if passed else 'fail':6} {perf}")
        if not status["common_screen_pass"]:
            print("Ranking omitted because the three fluids do not all pass.")
            continue
        metrics = compare_operating_point(group)
        best = next(r for r in metrics if r["metric"] == "COP_electric")
        print("Highest electrical COP at this point:", best["winning_fluids"])
        for clearance in (1.0, 2.0):
            design = ComparisonDesign(phase_clearance_K=clearance)
            passed = common_status(group, design)["common_screen_pass"]
            print(f"Common screen with {clearance:g} K phase clearance: {passed}")
    print(
        "\nPreliminary screening only. Equipment limits and exchanger feasibility remain unverified."
    )


if __name__ == "__main__":
    main()

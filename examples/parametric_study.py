"""Screen a small heat pump grid. Use --csv PATH to save all cycle records."""

import argparse
import csv
import sys
from pathlib import Path

import CoolProp


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, help="New CSV path (existing files are protected)")
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1] / "src"
    if (source / "geothermal_hthp").is_dir():
        sys.path.insert(0, str(source))

    from geothermal_hthp.heat_pumps.batch_solver import iter_batch_results
    from geothermal_hthp.heat_pumps.comparison import ComparisonDesign, common_status, group_operating_points
    from geothermal_hthp.heat_pumps.parametric_grid import ParametricGridDesign
    from geothermal_hthp.heat_pumps.screening import iter_screened_results

    grid = ParametricGridDesign(
        fluids=("R1233zd(E)", "R1336mzz(Z)", "R245fa"),
        evaporation_temperatures_C=(50.,54.,60.,70.),
        condensation_temperatures_C=(120.,125.,135.),
        compressor_efficiencies=(0.75,0.9),
        superheat_values_K=(5.,10.,15.,20.),
        subcooling_values_K=(0.,5.,15.),
        heating_capacity_kW=500., motor_efficiency=0.95,
        source_temperature_C=80., industrial_temperature_C=120.,
        source_approach_K=5., delivery_approach_K=5.,
    )
    rows = list(iter_screened_results(iter_batch_results(grid)))
    if any(r["calculation_status"] != "COMPLETED" for r in rows):
        raise RuntimeError("Incomplete cycle calculation")
    groups = group_operating_points(rows)
    if len(rows)!=864 or len(groups)!=288 or any(len(g)!=3 for g in groups.values()):
        raise RuntimeError("Unexpected grid size or incomplete group")
    print(f"CoolProp {CoolProp.__version__} | 500 kW heating | source 80 C | delivery 120 C")
    print(f"{len(rows)} cycles | {len(groups)} matched points")
    common = []
    for gap in (0.,0.5,1.,2.,3.,5.):
        design=ComparisonDesign(phase_clearance_K=gap)
        passed=[g for g in groups.values() if common_status(g,design)["common_screen_pass"]]
        if gap==0:
            common=passed
        print(f"Common points at {gap:g} K phase clearance: {len(passed)}")
    if not common:
        raise RuntimeError("No common points for the default screen")
    print("\nDefault screen | highest electrical COP on this sampled grid")
    print("Fluid          Passed   Individual COP   Common COP   Te(C) Tc(C) eta  SH(K) SC(K)")
    for fluid in grid.fluids:
        eligible=[r for r in rows if r["fluid"]==fluid and r["integrated_screen_pass"]]
        best=max((g[fluid] for g in common),key=lambda r:r["COP_electric"])
        print(f"{fluid:14} {len(eligible):6} {max(r['COP_electric'] for r in eligible):16.5f}"
              f" {best['COP_electric']:12.5f} {best['evaporation_temperature_C']:6g}"
              f" {best['condensation_temperature_C']:5g} {best['compressor_isentropic_efficiency']:4.2f}"
              f" {best['superheat_K']:5g} {best['subcooling_K']:5g}")
    print("Settings shown correspond to each common-domain maximum.")
    print("Preliminary screening only. Equipment feasibility remains unverified.")
    if args.csv:
        try:
            with args.csv.open("x",encoding="utf-8",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)
        except FileExistsError:
            parser.error("Choose a new CSV path. Existing file preserved.")
        print(f"Saved {len(rows)} rows including rejected cycles to {args.csv}")


if __name__=="__main__":
    main()

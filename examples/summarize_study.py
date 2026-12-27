"""Reproduce the published small-grid summaries from parametric_study.py --csv."""

import argparse
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path

AXES = {
    "evaporation_temperature_C": (50, 54, 60, 70),
    "condensation_temperature_C": (120, 125, 135),
    "compressor_isentropic_efficiency": (0.75, 0.9),
    "superheat_K": (5, 10, 15, 20),
    "subcooling_K": (0, 5, 15),
}
FIXED = {
    "source_temperature_C": 80,
    "industrial_temperature_C": 120,
    "heating_capacity_kW": 500,
    "motor_efficiency": 0.95,
    "screen_source_approach_K": 5,
    "screen_delivery_approach_K": 5,
    "screen_required_phase_clearance_K": 0,
}
REFERENCE = {
    "R1233zd(E)": (126, 5.29021, 3.98689),
    "R1336mzz(Z)": (21, 3.90940, 3.90940),
    "R245fa": (123, 4.41321, 3.84671),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def summarize(rows):
    groups = {key: {} for key in itertools.product(*AXES.values())}
    for i, row in enumerate(rows, 2):
        key = tuple(float(row[k]) for k in AXES)
        fluid = row["fluid"]
        require(key in groups and fluid in REFERENCE, f"Unexpected point at line {i}")
        require(fluid not in groups[key], f"Duplicate at line {i}")
        require(all(float(row[k]) == v for k, v in FIXED.items()), f"Settings at line {i}")
        require(row["calculation_status"] == "COMPLETED", f"Failed cycle at line {i}")
        accepted = {"True": True, "False": False}[row["integrated_screen_pass"]]
        result = None
        if accepted:
            margin = float(row["operating_phase_clearance_K"])
            cop = float(row["COP_electric"])
            power = float(row["compressor_electric_power_kW"])
            require(math.isfinite(margin) and margin > 0, f"Phase margin at line {i}")
            require(cop > 0 and math.isclose(power * cop, 500, rel_tol=1e-8), f"COP at line {i}")
            result = (cop, margin)
        groups[key][fluid] = result

    require(all(len(g) == 3 for g in groups.values()), "Incomplete grid")
    common = {k: g for k, g in groups.items() if all(g.values())}
    points = []
    for key, group in common.items():
        margin = min(v[1] for v in group.values())
        points.append((*key, margin, *(group[f][0] for f in REFERENCE)))
    counts = [(gap, sum(p[5] >= gap for p in points)) for gap in (0, 0.5, 1, 2, 3, 5)]
    require([n for _, n in counts] == [21, 15, 15, 12, 12, 3], f"Clearance mismatch {counts}")
    maxima = []
    for fluid, expected in REFERENCE.items():
        eligible = [g[fluid][0] for g in groups.values() if g[fluid]]
        best = max(common, key=lambda k: common[k][fluid][0])
        values = (len(eligible), max(eligible), common[best][fluid][0])
        require(values[0] == expected[0] and all(
            round(x, 5) == y for x, y in zip(values[1:], expected[1:], strict=True)
        ), f"Reference mismatch {fluid} {values}")
        require(best == (54, 125, 0.9, 20, 15), f"Unexpected maximum for {fluid}")
        maxima.append((fluid, *values, *best))
    return {
        "common_points.csv": [(*AXES, "minimum_clearance_K", *REFERENCE), *points],
        "clearance.csv": [("required_clearance_K", "common_points"), *counts],
        "maxima.csv": [("fluid", "accepted", "individual_max_COP", "common_max_COP",
                        *("common_" + k for k in AXES)), *maxima],
    }


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    original = digest(args.source)
    with args.source.open(encoding="utf-8-sig", newline="") as stream:
        tables = summarize(csv.DictReader(stream))
    require(digest(args.source) == original, "Input changed during processing")
    args.output.mkdir(parents=True, exist_ok=False)
    hashes = {}
    for name, rows in tables.items():
        path = args.output / name
        with path.open("x", encoding="utf-8", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows(rows)
        hashes[name] = digest(path)
        print(name, len(rows) - 1, "rows")
    manifest = {
        "source_sha256": original,
        "script_sha256": digest(Path(__file__)),
        "table_sha256": hashes,
        "scope": "Sampled grid only. COP columns in common_points are named by fluid.",
    }
    with (args.output / "manifest.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(manifest, stream, indent=2, sort_keys=True)
    print("PASS | 864 cycles | 288 matched points | 21 common points")


if __name__ == "__main__":
    main()

"""Small end-to-end checks using public APIs and real HEOS properties."""

import csv
from dataclasses import replace

import pytest

from geothermal_hthp.heat_pumps.batch_solver import iter_batch_results, write_batch_csv
from geothermal_hthp.heat_pumps.comparison import (
    ComparisonDesign,
    common_status,
    group_operating_points,
    iter_common_comparisons,
)
from geothermal_hthp.heat_pumps.cycle import CycleDesign, solve_cycle
from geothermal_hthp.heat_pumps.parametric_grid import ParametricGridDesign, iter_scenarios
from geothermal_hthp.heat_pumps.phase_boundary import (
    BoundaryDesign,
    BoundarySolver,
    solve_phase_boundary,
)
from geothermal_hthp.heat_pumps.screening import iter_screened_results
from geothermal_hthp.heat_pumps.thermal_envelope import (
    ThermalEnvelopeDesign,
    evaluate_thermal_envelope,
)

A, B, C = FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")
GRID = ParametricGridDesign(
    fluids=FLUIDS,
    evaporation_temperatures_C=(60.0,),
    condensation_temperatures_C=(125.0,),
    compressor_efficiencies=(0.75,),
    superheat_values_K=(10.0, 15.0),
    subcooling_values_K=(0.0, 5.0),
)


@pytest.fixture(scope="module")
def records():
    return list(iter_screened_results(iter_batch_results(GRID)))


def test_grid_identity_and_balance(records):
    inputs = list(iter_scenarios(GRID))
    assert len(inputs) == len(records) == 12
    assert len({r["scenario_id"] for r in records}) == 12
    for given, row in zip(inputs, records, strict=True):
        assert given["scenario_id"] == row["scenario_id"]
        assert row["calculation_status"] == "COMPLETED"
        assert row["condenser_capacity_kW"] == pytest.approx(500)
        assert row["evaporator_capacity_kW"] + row["compressor_shaft_power_kW"] == pytest.approx(
            500
        )
        assert row["COP_electric"] * row["compressor_electric_power_kW"] == pytest.approx(500)


@pytest.mark.parametrize(
    "fluid,cop,accepted",
    [
        (A, 3.41493903192, True),
        (B, 3.26749133472, False),
        (C, 3.20555082292, True),
    ],
)
def test_baseline_against_direct_cycle(records, fluid, cop, accepted):
    (row,) = [
        r
        for r in records
        if r["fluid"] == fluid and r["superheat_K"] == 10 and r["subcooling_K"] == 5
    ]
    direct = solve_cycle(CycleDesign(fluid=fluid))
    assert row["COP_electric"] == pytest.approx(cop, rel=1e-8)
    assert row["COP_electric"] == pytest.approx(direct["COP_electric"], rel=1e-10)
    assert row["actual_vapour_endpoint"] is accepted
    assert row["integrated_screen_pass"] is accepted


@pytest.mark.parametrize(
    "fluid,threshold", [(A, 0.1044134864), (B, 13.4258074771), (C, 2.3876997628)]
)
def test_continuous_envelope_and_discrete_screen(records, fluid, threshold):
    design = BoundaryDesign(
        fluid=fluid,
        evaporation_temperature_C=60.0,
        condensation_temperature_C=125.0,
        compressor_isentropic_efficiency=0.75,
    )
    boundary = solve_phase_boundary(design)
    solver = BoundarySolver(fluid)
    try:
        envelope = evaluate_thermal_envelope(design, ThermalEnvelopeDesign(), boundary, solver)
    finally:
        solver.clear_cache()
    assert envelope["preliminary_envelope_pass"]
    assert envelope["superheat_window_K"] == pytest.approx(15 - threshold, abs=1e-6)
    for row in records:
        if row["fluid"] == fluid:
            assert row["integrated_screen_pass"] is (threshold < row["superheat_K"] <= 15)


@pytest.mark.parametrize(
    "source,delivery,count", [(5, 5, 10), (10, 5, 4), (11, 5, 0), (5, 6, 0), (2, 2, 10)]
)
def test_approaches_survive_batch(source, delivery, count):
    grid = replace(GRID, source_approach_K=source, delivery_approach_K=delivery)
    batch = list(iter_batch_results(grid))
    implicit = list(iter_screened_results(batch))
    thermal = ThermalEnvelopeDesign(source_approach_K=source, delivery_approach_K=delivery)
    explicit = list(iter_screened_results(batch, thermal))
    assert len(implicit) == len(explicit) == 12
    for a, b in zip(implicit, explicit, strict=True):
        assert a["screen_source_approach_K"] == source
        assert a["screen_delivery_approach_K"] == delivery
        assert a["integrated_screen_pass"] == b["integrated_screen_pass"]
    assert sum(r["integrated_screen_pass"] for r in implicit) == count


@pytest.mark.parametrize("clearance,expected", [(0, 2), (1, 2), (1.57, 2), (1.58, 0), (2, 0)])
def test_common_phase_clearance(records, clearance, expected):
    design = ComparisonDesign(phase_clearance_K=clearance)
    points = list(iter_common_comparisons(reversed(records), design))
    assert len(points) == expected
    for point in points:
        rows = point["comparisons"]
        assert len(rows) == 21
        for row in rows:
            if row["metric"] == "compressor_discharge_temperature_C":
                assert row["relative_difference_percent"] is None
            if row["metric"] == "COP_electric":
                assert row["winning_fluids"] == A


def test_mixed_screen_settings_rejected(records):
    groups = group_operating_points(records)
    assert len(groups) == 4
    group = next(g for g in groups.values() if common_status(g)["common_screen_pass"])
    other = dict(group[B], screen_source_approach_K=4.0)
    with pytest.raises(ValueError, match="not identical"):
        common_status({**group, B: other})


def test_csv_round_trip(tmp_path, records):
    path = tmp_path / "batch.csv"
    assert write_batch_csv(path, GRID) == 12
    with path.open(encoding="utf-8", newline="") as stream:
        recovered = list(iter_screened_results(csv.DictReader(stream)))
    assert [r["scenario_id"] for r in recovered] == [r["scenario_id"] for r in records]
    assert list(iter_common_comparisons(recovered)) == list(iter_common_comparisons(records))

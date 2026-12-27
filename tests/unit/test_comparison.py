"""Regression tests for matched refrigerant comparisons."""

import math

import pytest

from geothermal_hthp.heat_pumps import comparison as c

A, B, C = FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")
TEMP = "compressor_discharge_temperature_C"
COP = "COP_electric"
INPUTS = {
    "evaporation_temperature_C": 54,
    "condensation_temperature_C": 125,
    "compressor_isentropic_efficiency": 0.9,
    "superheat_K": 20,
    "subcooling_K": 15,
    "source_temperature_C": 80,
    "industrial_temperature_C": 120,
    "motor_efficiency": 0.95,
    "heating_capacity_kW": 500,
    "reference_temperature_K": 298.15,
    "screen_source_temperature_C": 80,
    "screen_industrial_temperature_C": 120,
    "screen_source_approach_K": 5,
    "screen_delivery_approach_K": 5,
    "screen_maximum_superheat_K": 40,
    "screen_required_phase_clearance_K": 0,
}
# Synthetic metric values in A, B, C order and expected best fluid.
METRICS = {
    COP: ((4, 3.5, 3), A),
    "compressor_electric_power_kW": ((125, 143, 167), A),
    "pressure_ratio": ((5, 6, 5.5), A),
    TEMP: ((140, 128, 135), B),
    "refrigerant_mass_flow_kg_s": ((3, 5, 4), A),
    "suction_volume_flow_m3_h": ((700, 950, 600), C),
    "two_component_exergy_destruction_kW": ((50, 60, 55), A),
}


@pytest.fixture
def group():
    return {
        fluid: {
            **INPUTS,
            "fluid": fluid,
            "calculation_status": "COMPLETED",
            "cycle_valid": True,
            "integrated_screen_pass": True,
            "operating_phase_clearance_K": 2.0,
            **{key: values[i] for key, (values, _) in METRICS.items()},
        }
        for i, fluid in enumerate(FLUIDS)
    }


@pytest.mark.parametrize("fluids", [(), (A,), (A, A), (A, "unknown"), (B, C)])
def test_invalid_fluids(fluids):
    with pytest.raises(ValueError):
        c.ComparisonDesign(fluids=fluids)


def test_invalid_types():
    with pytest.raises(TypeError):
        c.ComparisonDesign(fluids=[A, B])
    with pytest.raises(TypeError):
        c.operating_key(None)
    with pytest.raises(TypeError):
        c.group_operating_points([], design={})


@pytest.mark.parametrize("name", [
    "phase_clearance_K", "relative_tie_tolerance", "absolute_tie_tolerance",
])
@pytest.mark.parametrize("value", [-1, True, None, "1", math.nan, math.inf])
def test_invalid_settings(name, value):
    with pytest.raises(ValueError):
        c.ComparisonDesign(**{name: value})


@pytest.mark.parametrize("field", INPUTS)
def test_mixed_conditions_rejected(group, field):
    row = group[B]
    row[field] = math.nextafter(row[field], math.inf)
    assert len(c.group_operating_points(group.values())) == 2
    for operation in (c.common_status, c.compare_operating_point):
        with pytest.raises(ValueError, match="not identical"):
            operation(group)


def test_csv_identity(group):
    assert set(c.OPERATING_FIELDS) == set(INPUTS)
    csv_row = {key: str(value) for key, value in INPUTS.items()}
    assert c.operating_key(csv_row) == c.operating_key(group[A])


def test_duplicate(group):
    with pytest.raises(ValueError, match="Duplicate"):
        c.group_operating_points([group[A], group[A].copy()])


@pytest.mark.parametrize("fluid", FLUIDS)
def test_incomplete_group(group, fluid):
    del group[fluid]
    assert c.common_status(group) == {
        "complete": False,
        "common_cycle_valid": False,
        "common_screen_pass": False,
    }
    assert not list(c.iter_common_comparisons(group.values()))


@pytest.mark.parametrize("fluid", FLUIDS)
@pytest.mark.parametrize("field,value,valid", [
    ("calculation_status", "FAILED", False),
    ("cycle_valid", False, False),
    ("integrated_screen_pass", False, True),
    ("operating_phase_clearance_K", 0, True),
])
def test_rejection(group, fluid, field, value, valid):
    group[fluid][field] = value
    status = c.common_status(group)
    assert status["common_cycle_valid"] is valid
    assert status["common_screen_pass"] is False
    with pytest.raises(ValueError, match="outside"):
        c.compare_operating_point(group)


@pytest.mark.parametrize("required,accepted", [(0, True), (2, True), (2.01, False)])
def test_clearance(group, required, accepted):
    design = c.ComparisonDesign(phase_clearance_K=required)
    assert c.common_status(group, design)["common_screen_pass"] is accepted


def test_cannot_relax(group):
    group[A]["screen_required_phase_clearance_K"] = 1
    with pytest.raises(ValueError, match="Cannot relax"):
        c.point_accepted(group[A], c.ComparisonDesign())


@pytest.mark.parametrize("reference", FLUIDS)
@pytest.mark.parametrize("metric", METRICS)
def test_reference_and_rank(group, reference, metric):
    design = c.ComparisonDesign(reference_fluid=reference)
    rows = c.compare_operating_point(group, design)
    assert len(rows) == 21
    selected = [r for r in rows if r["metric"] == metric]
    assert [r["fluid"] for r in selected] == list(FLUIDS)
    values, winner = METRICS[metric]
    ref = values[FLUIDS.index(reference)]
    for row, value in zip(selected, values, strict=True):
        assert row["preferred_direction"] == ("max" if metric == COP else "min")
        assert row["reference_fluid"] == reference
        assert row["reference_value"] == ref
        assert row["value"] == value
        assert row["difference_from_reference"] == value - ref
        assert row["is_winner"] is (row["fluid"] == winner)
        assert row["winner_count"] == 1
        assert row["winning_fluids"] == winner
        if metric == TEMP:
            assert row["relative_difference_percent"] is None
        else:
            expected = 100 * (value / ref - 1)
            assert row["relative_difference_percent"] == pytest.approx(expected)


@pytest.mark.parametrize("metric", METRICS)
@pytest.mark.parametrize("bad", [True, None, "bad", math.inf, math.nan])
def test_bad_metric(group, metric, bad):
    group[C][metric] = bad
    with pytest.raises(ValueError, match=metric):
        c.compare_operating_point(group)


def test_zero_reference(group):
    group[A][COP] = 0
    rows = c.compare_operating_point(group)
    for row in rows:
        if row["metric"] == COP:
            assert row["relative_difference_percent"] is None
            assert row["difference_from_reference"] == row["value"]


@pytest.mark.parametrize("relative,absolute,count", [
    (0, 0, 1), (0, 0.125, 2), (0.03125, 0, 2), (0.01, 0, 1),
])
def test_ties(group, relative, absolute, count):
    group[B][COP] = 3.875
    design = c.ComparisonDesign(
        relative_tie_tolerance=relative,
        absolute_tie_tolerance=absolute,
    )
    for row in c.compare_operating_point(group, design):
        if row["metric"] == COP:
            assert row["winner_count"] == count
            assert row["winning_fluids"] == ";".join(FLUIDS[:count])
            assert row["is_winner"] is (row["fluid"] in FLUIDS[:count])


def test_pair_and_iterator(group):
    design = c.ComparisonDesign(fluids=(B, C), reference_fluid=B)
    records = list(group.values())
    records.append(dict(group[B], subcooling_K=0))
    results = list(c.iter_common_comparisons(iter(records), design))
    assert len(results) == 1
    point = results[0]
    assert point["operating_key"] == c.operating_key(group[B])
    assert point["status"]["common_screen_pass"] is True
    assert len(point["comparisons"]) == 14
    assert {r["fluid"] for r in point["comparisons"]} == {B, C}

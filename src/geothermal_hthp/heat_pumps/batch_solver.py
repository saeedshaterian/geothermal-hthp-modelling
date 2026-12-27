"""Reusable batch thermodynamic cycle calculations.

The batch solver reuses the validated FluidSolver
implementation without modifying its thermodynamic
equations.

Thermal screening remains preliminary and does not
establish industrial equipment feasibility.
"""

from __future__ import annotations

import csv
from pathlib import Path
from types import SimpleNamespace

from geothermal_hthp.heat_pumps.cycle import (
    FluidSolver,
)

from geothermal_hthp.heat_pumps.parametric_grid import (
    ParametricGridDesign,
    iter_scenarios,
)


RESULT_FIELDS = (
    "calculation_status",
    "classification",
    "cycle_valid",
    "reference_discharge_phase",
    "actual_discharge_phase",
    "reference_discharge_quality",
    "actual_discharge_quality",
    "actual_discharge_liquid_mass_fraction",
    "actual_vapour_endpoint",
    "condenser_outlet_condition",
    "evaporation_pressure_bar",
    "condensation_pressure_bar",
    "pressure_ratio",
    "compressor_discharge_temperature_C",
    "discharge_superheat_K",
    "discharge_enthalpy_margin_kJ_kg",
    "expansion_outlet_quality",
    "specific_evaporator_heat_kJ_kg",
    "specific_condenser_heat_kJ_kg",
    "specific_compressor_work_kJ_kg",
    "refrigerant_mass_flow_kg_s",
    "suction_volume_flow_m3_s",
    "suction_volume_flow_m3_h",
    "evaporator_capacity_kW",
    "condenser_capacity_kW",
    "compressor_shaft_power_kW",
    "compressor_electric_power_kW",
    "motor_loss_kW",
    "COP_cycle",
    "COP_electric",
    "COP_Carnot_reference",
    "above_saturation_Carnot_reference",
    "compressor_exergy_destruction_kW",
    "expansion_exergy_destruction_kW",
    "two_component_exergy_destruction_kW",
    "energy_balance_residual_J_kg",
    "physical_checks_passed",
    "physical_checks_total",
    "failed_checks",
    "preliminary_coupling_screen_pass",
    "error_message",
)


def _unsolved_result(status, classification, message):
    result = {
        field: None
        for field in RESULT_FIELDS
    }

    result.update({
        "calculation_status": status,
        "classification": classification,
        "cycle_valid": False,
        "actual_vapour_endpoint": False,
        "preliminary_coupling_screen_pass": False,
        "physical_checks_passed": 0,
        "physical_checks_total": 0,
        "failed_checks": "",
        "error_message": message,
    })

    return result


def iter_batch_results(design=None):
    """Yield one result for every generated scenario.

    A single FluidSolver is reused for each refrigerant.
    Cache resources are released when the refrigerant
    changes or when iteration terminates.
    """

    if design is None:
        design = ParametricGridDesign()

    if not isinstance(
        design, ParametricGridDesign
    ):
        raise TypeError(
            "design must be ParametricGridDesign."
        )

    solver = None
    active_fluid = None

    try:
        for record in iter_scenarios(design):

            if record["fluid"] != active_fluid:

                if solver is not None:
                    solver.clear_cache()

                solver = FluidSolver(
                    record["fluid"]
                )

                active_fluid = record["fluid"]

            if not record["cycle_input_domain_pass"]:

                result = _unsolved_result(
                    "NOT_CALCULATED",
                    "REJECTED_INPUT_DOMAIN",
                    "Scenario outside cycle input domain.",
                )

            else:
                try:
                    solver_input = dict(record)
                    solver_input[
                        "reference_environment_temperature_K"
                    ] = record[
                        "reference_temperature_K"
                    ]

                    result = solver.calculate(
                        SimpleNamespace(**solver_input)
                    )

                except Exception as exc:
                    result = _unsolved_result(
                        "CALCULATION_FAILED",
                        "CALCULATION_FAILED",
                        f"{type(exc).__name__}: {exc}",
                    )

            if set(result) != set(RESULT_FIELDS):
                raise RuntimeError(
                    "Unexpected cycle result schema: "
                    + repr(
                        set(result)
                        ^ set(RESULT_FIELDS)
                    )
                )

            yield {
                **record,
                **result,
            }

    finally:
        if solver is not None:
            solver.clear_cache()


def solve_batch(design=None):
    """Materialize all batch results in memory."""

    return list(
        iter_batch_results(design)
    )


def write_batch_csv(path, design=None):
    """Stream results to a new round-trip precision CSV."""

    path = Path(path)

    count = 0

    records = iter_batch_results(design)

    try:
        with path.open(
            "x",
            encoding="utf-8",
            newline="",
        ) as stream:

            writer = None

            for record in records:

                if writer is None:
                    writer = csv.DictWriter(
                        stream,
                        fieldnames=list(record),
                        lineterminator="\n",
                    )

                    writer.writeheader()

                encoded = {
                    name: (
                        format(value, ".17g")
                        if isinstance(value, float)
                        else value
                    )
                    for name, value in record.items()
                }

                writer.writerow(encoded)

                count += 1

    finally:
        records.close()

    return count

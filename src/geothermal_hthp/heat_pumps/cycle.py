"""Steady-state vapour-compression heat pump cycle model.

The thermodynamic kernel is derived from the verified
multi-refrigerant research solver. Property calculations use
CoolProp HEOS with SI units.

Cycle validity describes the modelled thermodynamic endpoints.
It does not establish compressor or heat-exchanger feasibility.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from types import SimpleNamespace
from functools import lru_cache

import CoolProp as CP

FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")

VAPOUR_PHASES = {
    CP.iphase_gas,
    CP.iphase_supercritical_gas,
}

PHASE_NAMES = {
    CP.iphase_gas: "gas",
    CP.iphase_liquid: "liquid",
    CP.iphase_twophase: "twophase",
    CP.iphase_supercritical_gas: "supercritical_gas",
    CP.iphase_supercritical_liquid: "supercritical_liquid",
    CP.iphase_supercritical: "supercritical",
    CP.iphase_critical_point: "critical_point",
}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

class FluidSolver:

    def __init__(self, fluid):
        self.fluid = fluid
        self.model = CP.AbstractState("HEOS", fluid)
        self.tcrit = self.model.T_critical()

    def snapshot(self):
        model = self.model
        phase = model.phase()

        row = {
            "p": float(model.p()),
            "t": float(model.T()),
            "h": float(model.hmass()),
            "s": float(model.smass()),
            "rho": float(model.rhomass()),
            "phase": phase,
            "quality": (
                float(model.Q())
                if phase == CP.iphase_twophase
                else None
            ),
        }

        require(
            all(math.isfinite(row[key]) for key in (
                "p", "t", "h", "s", "rho"
            )),
            "Nonfinite thermodynamic state",
        )

        require(row["rho"] > 0, "Invalid density")

        return row

    @lru_cache(maxsize=None)
    def saturation(self, temperature, quality):
        self.model.update(
            CP.QT_INPUTS, quality, temperature
        )
        return self.snapshot()

    @lru_cache(maxsize=None)
    def suction(self, te, sh):
        pe = self.saturation(te, 1.0)["p"]

        self.model.update(CP.PT_INPUTS, pe, te + sh)

        return self.snapshot()

    @lru_cache(maxsize=None)
    def reference_discharge(self, te, tc, sh):
        inlet = self.suction(te, sh)
        pc = self.saturation(tc, 0.0)["p"]

        self.model.update(
            CP.PSmass_INPUTS, pc, inlet["s"]
        )

        return self.snapshot()

    @lru_cache(maxsize=None)
    def actual_discharge(self, te, tc, sh, eta):
        inlet = self.suction(te, sh)
        reference = self.reference_discharge(te, tc, sh)

        h2 = (
            inlet["h"]
            + (reference["h"] - inlet["h"]) / eta
        )

        pc = self.saturation(tc, 0.0)["p"]

        self.model.update(CP.HmassP_INPUTS, h2, pc)

        return self.snapshot()

    @lru_cache(maxsize=None)
    def condenser_outlet(self, tc, sc):
        saturated = self.saturation(tc, 0.0)

        if sc == 0:
            return saturated

        self.model.update(
            CP.PT_INPUTS,
            saturated["p"],
            tc - sc,
        )

        return self.snapshot()

    @lru_cache(maxsize=None)
    def expansion_outlet(self, te, tc, sc):
        pe = self.saturation(te, 1.0)["p"]
        outlet = self.condenser_outlet(tc, sc)

        self.model.update(
            CP.HmassP_INPUTS,
            outlet["h"],
            pe,
        )

        return self.snapshot()

    def clear_cache(self):
        for method in (
            self.saturation,
            self.suction,
            self.reference_discharge,
            self.actual_discharge,
            self.condenser_outlet,
            self.expansion_outlet,
        ):
            method.cache_clear()

    def calculate(self, row):
        te = float(row.evaporation_temperature_C) + 273.15
        tc = float(row.condensation_temperature_C) + 273.15

        sh = float(row.superheat_K)
        sc = float(row.subcooling_K)

        eta = float(row.compressor_isentropic_efficiency)
        motor = float(row.motor_efficiency)

        capacity = float(row.heating_capacity_kW)
        t0 = float(row.reference_environment_temperature_K)

        s1 = self.suction(te, sh)
        s2s = self.reference_discharge(te, tc, sh)
        s2 = self.actual_discharge(te, tc, sh, eta)
        s3 = self.condenser_outlet(tc, sc)
        s4 = self.expansion_outlet(te, tc, sc)

        hg = self.saturation(tc, 1.0)["h"]

        h1 = s1["h"]
        h2s = s2s["h"]
        h2 = s2["h"]
        h3 = s3["h"]
        h4 = s4["h"]

        qe = h1 - h4
        qc = h2 - h3
        work = h2 - h1

        require(
            min(qe, qc, work) > 0,
            "Nonpositive heat transfer or work",
        )

        mdot = capacity * 1000 / qc
        shaft = mdot * work / 1000
        electric = shaft / motor

        cop = qc / work
        cop_electric = capacity / electric

        ds_comp = s2["s"] - s1["s"]
        ds_exp = s4["s"] - s3["s"]

        ex_comp = t0 * mdot * ds_comp / 1000
        ex_exp = t0 * mdot * ds_exp / 1000

        energy_residual = qc - qe - work

        reference_vapour = (
            s2s["phase"] in VAPOUR_PHASES
        )

        reference_twophase = (
            s2s["phase"] == CP.iphase_twophase
        )

        actual_vapour = (
            s2["phase"] in VAPOUR_PHASES
        )

        saturated_liquid_outlet = (
            sc == 0
            and s3["quality"] is not None
            and abs(s3["quality"]) < 1e-10
        )

        checks = {
            "subcritical_condensation": tc < self.tcrit,
            "positive_pressure_lift": s2["p"] > s1["p"],
            "positive_temperature_lift": tc > te,
            "vapour_compressor_inlet":
                s1["phase"] in VAPOUR_PHASES,
            "vapour_actual_discharge": actual_vapour,
            "liquid_condenser_outlet": (
                s3["phase"] == CP.iphase_liquid
                or saturated_liquid_outlet
            ),
            "two_phase_expansion_outlet":
                s4["phase"] == CP.iphase_twophase,
            "valid_expansion_quality": (
                s4["quality"] is not None
                and 0 <= s4["quality"] <= 1
            ),
            "admissible_reference_phase": (
                reference_vapour or reference_twophase
            ),
            "positive_reference_work": h2s > h1,
            "actual_work_not_below_reference": h2 >= h2s,
            "isenthalpic_expansion": abs(h4 - h3) < 1e-4,
            "isentropic_reference":
                abs(s2s["s"] - s1["s"]) < 1e-4,
            "compressor_entropy_nondecreasing":
                ds_comp >= -1e-6,
            "expansion_entropy_nondecreasing":
                ds_exp >= -1e-6,
            "cycle_energy_balance":
                abs(energy_residual) < 1e-4,
            "heating_capacity_balance":
                abs(mdot * qc / 1000 - capacity) < 1e-7,
            "electrical_energy_balance": abs(
                mdot * qe / 1000
                + electric - (electric - shaft)
                - capacity
            ) < 1e-7,
            "compressor_efficiency_recovery":
                abs((h2s - h1) / work - eta) < 1e-7,
            "motor_efficiency_recovery":
                abs(shaft / electric - motor) < 1e-10,
        }

        valid = all(checks.values())

        if not valid:
            classification = "REJECTED_ENDPOINT_OR_REFERENCE"
        elif reference_twophase:
            classification = "ENDPOINT_PASS_REFERENCE_TWO_PHASE"
        else:
            classification = "ENDPOINT_PASS_REFERENCE_VAPOUR"

        return {
            "calculation_status": "COMPLETED",
            "classification": classification,
            "cycle_valid": valid,
            "reference_discharge_phase": PHASE_NAMES.get(
                s2s["phase"], "unknown"
            ),
            "actual_discharge_phase": PHASE_NAMES.get(
                s2["phase"], "unknown"
            ),
            "reference_discharge_quality": s2s["quality"],
            "actual_discharge_quality": s2["quality"],
            "actual_discharge_liquid_mass_fraction": (
                1 - s2["quality"]
                if s2["quality"] is not None
                else None
            ),
            "actual_vapour_endpoint": actual_vapour,
            "condenser_outlet_condition": (
                "SATURATED_LIQUID"
                if saturated_liquid_outlet
                else "SUBCOOLED_LIQUID"
            ),
            "evaporation_pressure_bar": s1["p"] / 1e5,
            "condensation_pressure_bar": s2["p"] / 1e5,
            "pressure_ratio": s2["p"] / s1["p"],
            "compressor_discharge_temperature_C":
                s2["t"] - 273.15,
            "discharge_superheat_K": s2["t"] - tc,
            "discharge_enthalpy_margin_kJ_kg":
                (h2 - hg) / 1000,
            "expansion_outlet_quality": s4["quality"],
            "specific_evaporator_heat_kJ_kg": qe / 1000,
            "specific_condenser_heat_kJ_kg": qc / 1000,
            "specific_compressor_work_kJ_kg": work / 1000,
            "refrigerant_mass_flow_kg_s": mdot,
            "suction_volume_flow_m3_s": mdot / s1["rho"],
            "suction_volume_flow_m3_h":
                3600 * mdot / s1["rho"],
            "evaporator_capacity_kW": mdot * qe / 1000,
            "condenser_capacity_kW": mdot * qc / 1000,
            "compressor_shaft_power_kW": shaft,
            "compressor_electric_power_kW": electric,
            "motor_loss_kW": electric - shaft,
            "COP_cycle": cop,
            "COP_electric": cop_electric,
            "COP_Carnot_reference": tc / (tc - te),
            "above_saturation_Carnot_reference":
                cop > tc / (tc - te),
            "compressor_exergy_destruction_kW": ex_comp,
            "expansion_exergy_destruction_kW": ex_exp,
            "two_component_exergy_destruction_kW":
                ex_comp + ex_exp,
            "energy_balance_residual_J_kg": energy_residual,
            "physical_checks_passed": sum(checks.values()),
            "physical_checks_total": len(checks),
            "failed_checks": ";".join(
                key for key, passed in checks.items()
                if not passed
            ),
            "preliminary_coupling_screen_pass": (
                valid and bool(row.input_thermal_screen_pass)
            ),
            "error_message": "",
        }

@dataclass(frozen=True)
class CycleDesign:
    """Input conditions for a single-stage heat pump cycle.

    Absolute operating temperatures are expressed in degrees Celsius.
    Temperature differences are expressed in kelvin.
    Heating capacity is expressed in kilowatts.
    Efficiencies are dimensionless fractions.

    Source and industrial temperatures are used for preliminary
    thermal screening, not finite-stream heat exchanger modelling.
    """

    fluid: str = "R1233zd(E)"
    source_temperature_C: float = 80.0
    industrial_temperature_C: float = 120.0
    evaporation_temperature_C: float = 60.0
    condensation_temperature_C: float = 125.0
    superheat_K: float = 10.0
    subcooling_K: float = 5.0
    compressor_isentropic_efficiency: float = 0.75
    motor_efficiency: float = 0.95
    heating_capacity_kW: float = 500.0
    reference_environment_temperature_K: float = 298.15

    def __post_init__(self):
        if self.fluid not in FLUIDS:
            raise ValueError(f"Unsupported refrigerant: {self.fluid}")

        for name, value in asdict(self).items():
            if name == "fluid":
                continue

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(f"Invalid numerical input: {name}")

        temperature_fields = (
            "source_temperature_C",
            "industrial_temperature_C",
            "evaporation_temperature_C",
            "condensation_temperature_C",
        )

        for name in temperature_fields:
            if getattr(self, name) <= -273.15:
                raise ValueError(f"Non-positive absolute temperature: {name}")

        if self.reference_environment_temperature_K <= 0.0:
            raise ValueError("Reference temperature must be positive")

        if self.heating_capacity_kW <= 0.0:
            raise ValueError("Heating capacity must be positive")

        if not 0.0 < self.compressor_isentropic_efficiency <= 1.0:
            raise ValueError("Compressor efficiency must lie in (0, 1]")

        if not 0.0 < self.motor_efficiency <= 1.0:
            raise ValueError("Motor efficiency must lie in (0, 1]")

        if self.superheat_K <= 0.0:
            raise ValueError("Cycle suction superheat must be positive")

        if self.subcooling_K < 0.0:
            raise ValueError("Subcooling must be non-negative")

        if self.condensation_temperature_C <= self.evaporation_temperature_C:
            raise ValueError("Condensation temperature must exceed evaporation")

        model = CP.AbstractState("HEOS", self.fluid)

        te = self.evaporation_temperature_C + 273.15
        tc = self.condensation_temperature_C + 273.15

        if not model.Ttriple() < te < tc < model.T_critical():
            raise ValueError("Temperatures outside the saturation domain")

        if tc - self.subcooling_K <= model.Ttriple():
            raise ValueError("Condenser outlet below the triple-point limit")

    def to_record(self):
        """Return the input mapping expected by the numerical kernel."""

        record = asdict(self)

        record["temperature_lift_K"] = (
            self.condensation_temperature_C
            - self.evaporation_temperature_C
        )

        model = CP.AbstractState("HEOS", self.fluid)

        record["critical_temperature_margin_K"] = (
            model.T_critical()
            - self.condensation_temperature_C
            - 273.15
        )

        record["source_hot_end_approach_K"] = (
            self.source_temperature_C
            - self.evaporation_temperature_C
            - self.superheat_K
        )

        record["condensation_delivery_margin_K"] = (
            self.condensation_temperature_C
            - self.industrial_temperature_C
        )

        record["saturation_domain_pass"] = True

        record["input_thermal_screen_pass"] = (
            record["source_hot_end_approach_K"] >= 5.0
            and record["condensation_delivery_margin_K"] >= 5.0
        )

        return record


def solve_cycle(design: CycleDesign) -> dict:
    """Calculate one cycle and return performance and validity diagnostics.

    A thermodynamically rejected endpoint may still have diagnostic
    performance values. Check cycle_valid before interpreting COP.

    The preliminary thermal screen is not a full equipment model.
    """

    if not isinstance(design, CycleDesign):
        raise TypeError("design must be a CycleDesign instance")

    solver = FluidSolver(design.fluid)

    try:
        return solver.calculate(SimpleNamespace(**design.to_record()))
    finally:
        solver.clear_cache()

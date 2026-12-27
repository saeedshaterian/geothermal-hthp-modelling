"""Configurable operating scenario generation.

The grid preserves the exact binary representation of
floating-point inputs.

Grid generation does not establish thermodynamic cycle
validity or industrial operating feasibility.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from itertools import product
from numbers import Real
from pathlib import Path

import CoolProp as CP
import numpy as np


SUPPORTED_FLUIDS = (
    "R1233zd(E)",
    "R1336mzz(Z)",
    "R245fa",
)

DEFAULT_EVAPORATION_C = tuple(
    float(x)
    for x in np.linspace(40.0, 80.0, 21)
)

DEFAULT_CONDENSATION_C = tuple(
    float(x)
    for x in np.linspace(100.0, 150.0, 21)
)

DEFAULT_COMPRESSOR_EFFICIENCY = tuple(
    float(x)
    for x in np.linspace(0.60, 0.90, 7)
)

DEFAULT_SUPERHEAT_K = (
    5.0, 10.0, 15.0, 20.0
)

DEFAULT_SUBCOOLING_K = (
    0.0, 5.0, 10.0, 15.0
)

COMMON_BASELINE = (
    60.0, 125.0, 0.75, 10.0, 5.0
)

PARAMETER_FIELDS = (
    "fluid",
    "evaporation_temperature_C",
    "condensation_temperature_C",
    "compressor_isentropic_efficiency",
    "superheat_K",
    "subcooling_K",
)


def _finite_real(name, value):
    if (
        isinstance(value, bool)
        or not isinstance(value, Real)
        or not math.isfinite(float(value))
    ):
        raise ValueError(
            f"{name} must be a finite real number."
        )

    return float(value)


def _numeric_axis(name, values, predicate):
    if isinstance(values, (str, bytes)):
        raise ValueError(
            f"{name} must be a numeric sequence."
        )

    try:
        values = tuple(values)

    except TypeError as exc:
        raise ValueError(
            f"{name} must be a numeric sequence."
        ) from exc

    if not values:
        raise ValueError(
            f"{name} cannot be empty."
        )

    normalized = tuple(
        _finite_real(name, value)
        for value in values
    )

    if len(set(normalized)) != len(normalized):
        raise ValueError(
            f"{name} contains duplicate values."
        )

    if not all(
        predicate(value)
        for value in normalized
    ):
        raise ValueError(
            f"{name} contains values outside its domain."
        )

    return normalized


@dataclass(frozen=True)
class ParametricGridDesign:
    """Immutable specification of a parameter grid."""

    fluids: tuple[str, ...] = SUPPORTED_FLUIDS

    evaporation_temperatures_C: tuple[float, ...] = (
        DEFAULT_EVAPORATION_C
    )

    condensation_temperatures_C: tuple[float, ...] = (
        DEFAULT_CONDENSATION_C
    )

    compressor_efficiencies: tuple[float, ...] = (
        DEFAULT_COMPRESSOR_EFFICIENCY
    )

    superheat_values_K: tuple[float, ...] = (
        DEFAULT_SUPERHEAT_K
    )

    subcooling_values_K: tuple[float, ...] = (
        DEFAULT_SUBCOOLING_K
    )

    source_temperature_C: float = 80.0

    industrial_temperature_C: float = 120.0

    source_approach_K: float = 5.0

    delivery_approach_K: float = 5.0

    motor_efficiency: float = 0.95

    heating_capacity_kW: float = 500.0

    reference_temperature_K: float = 298.15

    def __post_init__(self):
        if isinstance(self.fluids, (str, bytes)):
            raise ValueError(
                "fluids must be a sequence."
            )

        try:
            fluids = tuple(self.fluids)

        except TypeError as exc:
            raise ValueError(
                "fluids must be a sequence."
            ) from exc

        if not fluids:
            raise ValueError(
                "At least one fluid is required."
            )

        if any(
            not isinstance(fluid, str)
            or fluid not in SUPPORTED_FLUIDS
            for fluid in fluids
        ):
            raise ValueError(
                "Unsupported refrigerant."
            )

        if len(set(fluids)) != len(fluids):
            raise ValueError(
                "Duplicate refrigerants."
            )

        object.__setattr__(
            self, "fluids", fluids
        )

        axes = (
            (
                "evaporation_temperatures_C",
                lambda x: x > -273.15,
            ),
            (
                "condensation_temperatures_C",
                lambda x: x > -273.15,
            ),
            (
                "compressor_efficiencies",
                lambda x: 0.0 < x <= 1.0,
            ),
            (
                "superheat_values_K",
                lambda x: 0.0 < x <= 40.0,
            ),
            (
                "subcooling_values_K",
                lambda x: x >= 0.0,
            ),
        )

        for name, predicate in axes:
            values = _numeric_axis(
                name,
                getattr(self, name),
                predicate,
            )

            object.__setattr__(
                self, name, values
            )

        for name in (
            "source_temperature_C",
            "industrial_temperature_C",
            "source_approach_K",
            "delivery_approach_K",
            "motor_efficiency",
            "heating_capacity_kW",
            "reference_temperature_K",
        ):
            value = _finite_real(
                name, getattr(self, name)
            )

            object.__setattr__(
                self, name, value
            )

        if self.source_temperature_C <= -273.15:
            raise ValueError(
                "Source temperature must exceed absolute zero."
            )

        if self.industrial_temperature_C <= -273.15:
            raise ValueError(
                "Industrial temperature must exceed absolute zero."
            )

        if self.source_approach_K <= 0.0:
            raise ValueError(
                "Source approach must be positive."
            )

        if self.delivery_approach_K <= 0.0:
            raise ValueError(
                "Delivery approach must be positive."
            )

        if not 0.0 < self.motor_efficiency <= 1.0:
            raise ValueError(
                "Motor efficiency must be in (0, 1]."
            )

        if self.heating_capacity_kW <= 0.0:
            raise ValueError(
                "Heating capacity must be positive."
            )

        if self.reference_temperature_K <= 0.0:
            raise ValueError(
                "Reference temperature must be positive."
            )

    @property
    def scenarios_per_fluid(self):
        return math.prod((
            len(self.evaporation_temperatures_C),
            len(self.condensation_temperatures_C),
            len(self.compressor_efficiencies),
            len(self.superheat_values_K),
            len(self.subcooling_values_K),
        ))

    @property
    def scenario_count(self):
        return (
            len(self.fluids)
            * self.scenarios_per_fluid
        )


def scenario_key(record):
    """Return exact binary64 parameter identity."""

    return (
        record["fluid"],

        *(
            float(record[field]).hex()
            for field in PARAMETER_FIELDS[1:]
        ),
    )


def iter_scenarios(design=None):
    """Yield deterministic operating scenario records."""

    if design is None:
        design = ParametricGridDesign()

    if not isinstance(
        design, ParametricGridDesign
    ):
        raise TypeError(
            "design must be ParametricGridDesign."
        )

    for fluid_index, fluid in enumerate(
        design.fluids, start=1
    ):
        state = CP.AbstractState(
            "HEOS", fluid
        )

        triple_k = float(
            state.Ttriple()
        )

        critical_k = float(
            state.T_critical()
        )

        axes = product(
            design.evaporation_temperatures_C,
            design.condensation_temperatures_C,
            design.compressor_efficiencies,
            design.superheat_values_K,
            design.subcooling_values_K,
        )

        for index, values in enumerate(
            axes, start=1
        ):
            te, tc, eta, sh, sc = values

            te_k = te + 273.15
            tc_k = tc + 273.15

            saturation_domain_pass = (
                triple_k < te_k
                < tc_k < critical_k
            )

            subcooling_domain_pass = (
                tc_k - sc > triple_k
            )

            source_approach = (
                design.source_temperature_C
                - te
                - sh
            )

            delivery_margin = (
                tc
                - design.industrial_temperature_C
            )

            thermal_screen_pass = (
                saturation_domain_pass
                and source_approach
                >= design.source_approach_K
                and delivery_margin
                >= design.delivery_approach_K
            )

            yield {
                "scenario_id":
                    f"MR-{fluid_index:02d}-{index:06d}",

                "fluid":
                    fluid,

                "historical_grid_scenario_id":
                    f"CP-{index:06d}",

                "evaporation_temperature_C":
                    te,

                "condensation_temperature_C":
                    tc,

                "compressor_isentropic_efficiency":
                    eta,

                "superheat_K":
                    sh,

                "subcooling_K":
                    sc,

                "source_temperature_C":
                    design.source_temperature_C,

                "industrial_temperature_C":
                    design.industrial_temperature_C,

                "motor_efficiency":
                    design.motor_efficiency,

                "heating_capacity_kW":
                    design.heating_capacity_kW,

                "reference_temperature_K":
                    design.reference_temperature_K,

                "source_approach_K":
                    design.source_approach_K,

                "delivery_approach_K":
                    design.delivery_approach_K,

                "temperature_lift_K":
                    tc - te,

                "critical_temperature_margin_K":
                    critical_k - tc_k,

                "source_hot_end_approach_K":
                    source_approach,

                "condensation_delivery_margin_K":
                    delivery_margin,

                "saturation_domain_pass":
                    bool(saturation_domain_pass),

                "subcooling_domain_pass":
                    bool(subcooling_domain_pass),

                "input_thermal_screen_pass":
                    bool(thermal_screen_pass),

                "cycle_input_domain_pass":
                    bool(
                        saturation_domain_pass
                        and subcooling_domain_pass
                    ),

                "is_common_baseline":
                    values == COMMON_BASELINE,

                "cycle_calculation_status":
                    "NOT_EXECUTED",
            }


def generate_grid(design=None):
    """Materialize a grid as a list of records."""

    return list(
        iter_scenarios(design)
    )


def write_grid_csv(path, design=None):
    """Write a new CSV using round-trip float precision."""

    path = Path(path)

    records = iter_scenarios(design)

    first = next(records)

    count = 0

    def encode(record):
        return {
            name: (
                format(value, ".17g")
                if isinstance(value, float)
                else value
            )
            for name, value in record.items()
        }

    with path.open(
        "x",
        encoding="utf-8",
        newline="",
    ) as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=list(first),
            lineterminator="\n",
        )

        writer.writeheader()

        writer.writerow(
            encode(first)
        )

        count += 1

        for record in records:
            writer.writerow(
                encode(record)
            )

            count += 1

    return count

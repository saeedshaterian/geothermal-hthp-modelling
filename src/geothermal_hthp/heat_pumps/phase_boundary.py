"""Continuous compressor-discharge phase boundaries.

The model identifies equilibrium saturation thresholds using
CoolProp HEOS and a bracketed Brent root solver.

The boundary is not a compressor safety limit or an equipment
operating guarantee. Thermal screening uses the historical
80 C source, 120 C sink and 5 K approach assumptions.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import CoolProp as CP
import numpy as np
from scipy.optimize import brentq

FLUIDS = ("R1233zd(E)", "R1336mzz(Z)", "R245fa")

SH_MIN = 0.0

SH_MAX = 40.0

SH_SCAN = np.linspace(SH_MIN, SH_MAX, 81)

ROOT_XTOL = 1e-8

ROOT_RTOL = 1e-12

ROOT_RESIDUAL_LIMIT = 1e-3

PHASE_MARGIN_TOL = 1e-3

BOUNDARY_PROBE_K = 0.01

SOURCE_C = 80.0

SINK_C = 120.0

APPROACH_K = 5.0

VAPOUR_PHASES = {
    CP.iphase_gas,
    CP.iphase_supercritical_gas,
}

def require(condition, message):
    if not condition:
        raise RuntimeError(message)

class BoundarySolver:

    def __init__(self, fluid):
        self.fluid = fluid
        self.model = CP.AbstractState("HEOS", fluid)
        self.tcrit = self.model.T_critical()

    @lru_cache(maxsize=None)
    def saturation_vapour(self, temperature):
        self.model.update(CP.QT_INPUTS, 1.0, temperature)

        return (
            float(self.model.p()),
            float(self.model.hmass()),
            float(self.model.smass()),
        )

    @lru_cache(maxsize=None)
    def suction(self, te, sh):
        pe, hg, sg = self.saturation_vapour(te)

        if sh == 0:
            return hg, sg

        self.model.update(CP.PT_INPUTS, pe, te + sh)

        return (
            float(self.model.hmass()),
            float(self.model.smass()),
        )

    @lru_cache(maxsize=None)
    def reference(self, te, tc, sh):
        h1, s1 = self.suction(te, sh)
        pc, _, _ = self.saturation_vapour(tc)

        self.model.update(CP.PSmass_INPUTS, pc, s1)

        h2s = float(self.model.hmass())

        require(h2s > h1, "Nonpositive reference work")

        return h1, h2s

    def margin(self, te, tc, eta, sh):
        h1, h2s = self.reference(te, tc, float(sh))
        _, hg, _ = self.saturation_vapour(tc)

        h2 = h1 + (h2s - h1) / eta

        value = h2 - hg

        require(math.isfinite(value), "Nonfinite phase margin")

        return value

    def flash(self, te, tc, eta, sh):
        h1, h2s = self.reference(te, tc, float(sh))
        pc, hg, _ = self.saturation_vapour(tc)

        target = h1 + (h2s - h1) / eta

        self.model.update(CP.HmassP_INPUTS, target, pc)

        phase = self.model.phase()
        actual_h = float(self.model.hmass())

        return {
            "phase_code": int(phase),
            "vapour_endpoint": phase in VAPOUR_PHASES,
            "flash_margin_J_kg": actual_h - hg,
            "flash_enthalpy_residual_J_kg": actual_h - target,
            "temperature_C": float(self.model.T()) - 273.15,
            "quality": (
                float(self.model.Q())
                if phase == CP.iphase_twophase
                else None
            ),
        }

    def solve(self, te_c, tc_c, eta):
        te = te_c + 273.15
        tc = tc_c + 273.15

        require(te < tc < self.tcrit, "Invalid thermal domain")

        values = np.array([
            self.margin(te, tc, eta, sh)
            for sh in SH_SCAN
        ])

        increments = np.diff(values)

        monotonic = bool(
            np.all(increments >= -PHASE_MARGIN_TOL)
        )

        roots = []

        for i in range(len(SH_SCAN) - 1):
            a = float(SH_SCAN[i])
            b = float(SH_SCAN[i + 1])

            fa = float(values[i])
            fb = float(values[i + 1])

            if fa == 0:
                roots.append(a)

            elif fa * fb < 0:
                root = brentq(
                    lambda sh: self.margin(te, tc, eta, sh),
                    a,
                    b,
                    xtol=ROOT_XTOL,
                    rtol=ROOT_RTOL,
                )

                roots.append(float(root))

        if values[-1] == 0:
            roots.append(SH_MAX)

        roots = sorted(set(round(r, 10) for r in roots))

        threshold = None
        root_residual = None
        below_margin = None
        above_margin = None
        below_vapour = None
        above_vapour = None

        if not monotonic or len(roots) > 1:
            classification = "COMPLEX_BOUNDARY_REVIEW"

        elif values[0] > PHASE_MARGIN_TOL:
            classification = "VAPOUR_AT_ZERO_SUPERHEAT"
            threshold = 0.0

        elif len(roots) == 1:
            classification = "BOUNDARY_RESOLVED"
            threshold = roots[0]

            root_residual = abs(
                self.margin(te, tc, eta, threshold)
            )

            require(
                root_residual <= ROOT_RESIDUAL_LIMIT,
                "Root residual exceeds tolerance",
            )

            if threshold > SH_MIN:
                below = max(
                    SH_MIN, threshold - BOUNDARY_PROBE_K
                )

                below_margin = self.margin(te, tc, eta, below)

                below_vapour = self.flash(
                    te, tc, eta, below
                )["vapour_endpoint"]

            if threshold < SH_MAX:
                above = min(
                    SH_MAX, threshold + BOUNDARY_PROBE_K
                )

                above_margin = self.margin(te, tc, eta, above)

                above_vapour = self.flash(
                    te, tc, eta, above
                )["vapour_endpoint"]

        elif values[-1] < -PHASE_MARGIN_TOL:
            classification = "BOUNDARY_ABOVE_SEARCH_DOMAIN"

        else:
            classification = "BOUNDARY_LIMIT_REVIEW"

        source_limit = SOURCE_C - te_c - APPROACH_K
        sink_pass = tc_c - SINK_C >= APPROACH_K

        source_margin = None
        source_vapour = False

        if 0 <= source_limit <= SH_MAX:
            source_margin = self.margin(
                te, tc, eta, source_limit
            )

            source_vapour = (
                source_margin > PHASE_MARGIN_TOL
                and self.flash(
                    te, tc, eta, source_limit
                )["vapour_endpoint"]
            )

        source_headroom = (
            source_limit - threshold
            if threshold is not None
            else None
        )

        return {
            "boundary_classification": classification,
            "boundary_superheat_K": threshold,
            "sampled_monotonic_margin": monotonic,
            "detected_root_count": len(roots),
            "margin_at_zero_SH_J_kg": float(values[0]),
            "margin_at_40K_SH_J_kg": float(values[-1]),
            "minimum_sampled_increment_J_kg":
                float(increments.min()),
            "root_residual_J_kg": root_residual,
            "below_boundary_margin_J_kg": below_margin,
            "above_boundary_margin_J_kg": above_margin,
            "below_boundary_vapour_endpoint": below_vapour,
            "above_boundary_vapour_endpoint": above_vapour,
            "source_maximum_superheat_K": source_limit,
            "source_superheat_headroom_K": source_headroom,
            "source_limit_margin_J_kg": source_margin,
            "source_limit_vapour_endpoint": source_vapour,
            "sink_temperature_screen_pass": sink_pass,
            "source_sink_vapour_screen_pass": (
                source_vapour and sink_pass
            ),
        }

    def clear_cache(self):
        self.saturation_vapour.cache_clear()
        self.suction.cache_clear()
        self.reference.cache_clear()

@dataclass(frozen=True)
class BoundaryDesign:
    """Validated inputs for a continuous discharge phase boundary."""

    fluid: str = "R1233zd(E)"
    evaporation_temperature_C: float = 60.0
    condensation_temperature_C: float = 125.0
    compressor_isentropic_efficiency: float = 0.75

    def __post_init__(self):
        if self.fluid not in FLUIDS:
            raise ValueError("Unsupported refrigerant")

        for name in (
            "evaporation_temperature_C",
            "condensation_temperature_C",
            "compressor_isentropic_efficiency",
        ):
            value = getattr(self, name)

            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"{name} must be a finite real number"
                )

        eta = self.compressor_isentropic_efficiency

        if not 0.0 < eta <= 1.0:
            raise ValueError(
                "Compressor efficiency must be in (0, 1]"
            )

        te = self.evaporation_temperature_C + 273.15
        tc = self.condensation_temperature_C + 273.15

        state = CP.AbstractState("HEOS", self.fluid)

        if not state.Ttriple() < te < tc < state.T_critical():
            raise ValueError(
                "Temperatures must satisfy the subcritical "
                "saturation domain"
            )


def solve_phase_boundary(design: BoundaryDesign) -> dict:
    """Return the theoretical boundary and historical thermal screen.

    Superheat is searched over 0 to 40 K. A resolved saturation
    boundary does not itself guarantee a strictly vapour discharge.

    Sampled monotonicity is not proof of global monotonicity.
    """

    if not isinstance(design, BoundaryDesign):
        raise TypeError("design must be a BoundaryDesign")

    solver = BoundarySolver(design.fluid)

    try:
        return solver.solve(
            design.evaporation_temperature_C,
            design.condensation_temperature_C,
            design.compressor_isentropic_efficiency,
        )
    finally:
        solver.clear_cache()


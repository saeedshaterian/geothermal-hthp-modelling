# Geothermal Heat Recovery and Industrial High-Temperature Heat Pump Modelling

**Saeed Shaterian Bidgoli**

Petroleum Engineering | Computational Energy Systems Engineering

## Research motivation

My interest in geothermal energy developed from my work on
pressure-dependent permeability and porosity in carbonate rocks.
In reservoir engineering, changes in permeability influence the
pressure difference required to maintain a given flow rate.
For geothermal heat production, this relationship also affects
the electrical power required to circulate the working fluid.

Industrial heat recovery introduces a second constraint.
The temperature of a geothermal resource may be insufficient
for a particular industrial process, even when the available
thermal energy is substantial.

I am developing this project to investigate the interaction
between geothermal heat supply and high-temperature heat pumps.
My main interest is how reservoir flow conditions influence
the overall energy performance of the combined system.

## Research question

How do geothermal production temperature, hydraulic resistance
and reinjection temperature influence the electrical power
required to deliver industrial process heat through a
high-temperature heat pump?

## Engineering problem

Increasing the geothermal reinjection temperature can reduce
the temperature lift required by a heat pump under suitable
heat exchanger conditions.

However, a smaller temperature difference across the geothermal
circuit reduces the heat extracted per unit mass of water.
Meeting a fixed thermal demand may therefore require a higher
circulation rate and greater pumping power.

The project will investigate this trade-off by evaluating
the geothermal circuit and the heat pump cycle within a
common energy balance.

## Research objectives

- Characterise the thermophysical properties of candidate working fluids.
- Develop a steady-state vapour compression heat pump model.
- Quantify compressor power and geothermal circulation requirements.
- Investigate the influence of hydraulic resistance on system performance.
- Examine the effect of geothermal reinjection temperature.
- Evaluate heat exchanger performance and temperature constraints.
- Investigate component irreversibilities through exergy analysis.
- Assess operating conditions through numerical optimisation.
- Evaluate the economic implications of industrial heat recovery.

## Physical framework

The following equations define the intended modelling framework.
Their implementation and validation will be documented as the
project develops.

### Geothermal heat extraction

For a steady geothermal water stream, neglecting changes in
kinetic and potential energy across the heat extraction unit,

$$
\dot{Q}_{geo}
=
\dot{m}_{geo}
(h_{prod}-h_{inj})
$$

For approximately constant specific heat capacity,

$$
\dot{Q}_{geo}
\approx
\dot{m}_{geo} c_p
(T_{prod}-T_{inj})
$$

### Geothermal pumping power

For an incompressible fluid with an effective hydraulic pressure
loss across the circulation system,

$$
\dot{W}_{pump}
=
\frac{\Delta P \dot{V}}{\eta_{pump}}
$$

The pressure loss may depend on flow rate, reservoir properties,
well geometry and surface equipment.

### Heat pump energy balance

For a steady cycle with negligible external heat losses,

$$
\dot{Q}_{cond}
=
\dot{Q}_{evap}
+
\dot{W}_{comp}
$$

### Heating coefficient of performance

$$
COP_{HP}
=
\frac{\dot{Q}_{cond}}
{\dot{W}_{comp}}
$$

### Integrated system performance

$$
COP_{system}
=
\frac{\dot{Q}_{useful}}
{\dot{W}_{comp}+\dot{W}_{pump}+\dot{W}_{aux}}
$$

The system boundary includes the electrical demand associated
with geothermal circulation and auxiliary equipment.
Motor efficiencies and heat losses will be treated explicitly
when the component models are developed.

## Working fluid assessment

The initial thermophysical property assessment includes six fluids.

| Fluid | Critical temperature (C) | Critical pressure (MPa) |
|---|---:|---:|
| Water | 373.9460 | 22.06400 |
| R1233zd(E) | 165.7100 | 3.58275 |
| R1336mzz(Z) | 171.3500 | 2.90371 |
| R245fa | 153.8600 | 3.65100 |
| R134a | 101.0620 | 4.05928 |
| Carbon dioxide | 30.9782 | 7.37730 |

These values were calculated using CoolProp 8.1.0.

For an illustrative condensation temperature of 125 degrees
Celsius, R1233zd(E), R1336mzz(Z) and R245fa satisfy the
critical-temperature requirement for subcritical condensation.

Further assessment will consider operating pressure, compressor
discharge temperature, thermodynamic performance, environmental
impact and equipment limitations.

Carbon dioxide is retained for future investigation of
transcritical cycle configurations.

## Current implementation

The current development stage provides:

- A Python research package with a modular source structure.
- Thermodynamic property calculations using CoolProp.
- A public scientific environment verification script.
- Forty automated thermodynamic property tests.
- A dependency snapshot for the Windows Python 3.12 environment.

The heat pump cycle, geothermal reservoir coupling, heat exchanger
models and economic assessment remain under development.

## Scientific verification

The initial test suite covers the following properties and
physical relationships.

| Verification category | Test cases |
|---|---:|
| Water reference properties | 4 |
| Critical temperatures | 6 |
| Critical pressures | 6 |
| Critical and triple point ordering | 6 |
| Water state reconstruction | 4 |
| Refrigerant state reconstruction | 3 |
| Saturation pressure behaviour | 3 |
| Enthalpy of vaporisation | 3 |
| Subcritical condensation screening | 3 |
| Critical temperature limitations | 2 |
| Total | 40 |

The tests assess numerical consistency, physical ordering and
selected reference ranges.

Independent experimental validation of the heat pump cycle
will be addressed after the corresponding models are implemented.

## Repository structure

| Directory | Purpose |
|---|---|
| src/geothermal_hthp | Scientific Python package |
| tests/unit | Automated property tests |
| scripts | Public verification utilities |
| docs/development | Development history |

## Installation

The initial development environment uses Python 3.12.10.

From the repository root, install the scientific dependencies
inside a dedicated virtual environment.

    python -m venv .venv

On Windows PowerShell, install the recorded dependency versions.

    .\.venv\Scripts\python.exe -m pip install -r requirements-lock-windows-py312.txt

For other compatible environments, the general dependency list
is available through requirements.txt.

    python -m pip install -r requirements.txt

## Running the verification

From an activated environment, run the following commands
from the repository root.

    python scripts/verify_environment.py
    python -m pytest -v
    python -m ruff check src tests scripts

The public verification script reports the computing environment,
water properties, working fluid critical properties and a
thermodynamic state reconstruction example.

## Reproducibility

The initial verification environment consists of:

| Component | Version |
|---|---|
| Python | 3.12.10 |
| CoolProp | 8.1.0 |
| NumPy | 2.5.5 |
| SciPy | 1.18.1 |
| Pandas | 3.1.2 |
| Matplotlib | 3.11.2 |
| Pytest | 9.2.0 |

The Windows dependency snapshot records the complete set of
scientific and development packages installed during the initial
verification.

## Planned development

1. Thermodynamic state definitions and property interfaces.
2. Single-stage vapour compression cycle modelling.
3. Working fluid selection and temperature-lift sensitivity.
4. Geothermal flow and hydraulic resistance modelling.
5. Integration of geothermal heat supply and heat pump operation.
6. Heat exchanger and exergy analysis.
7. Thermal energy storage integration.
8. Numerical optimisation and techno-economic assessment.
9. Comparison with published experimental data.

## Development history

The development record is maintained in the
[project changelog](docs/development/CHANGELOG.md).

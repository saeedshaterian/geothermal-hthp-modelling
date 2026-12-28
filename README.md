
# Geothermal Heat Recovery and Industrial High-Temperature Heat Pump Modelling

[![Scientific verification](https://github.com/saeedshaterian/geothermal-hthp-modelling/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/saeedshaterian/geothermal-hthp-modelling/actions/workflows/ci.yml)
[![Release](docs/badges/release.svg)](https://github.com/saeedshaterian/geothermal-hthp-modelling/releases/latest)
[![Python](docs/badges/python.svg)](https://www.python.org/)
[![CoolProp](docs/badges/coolprop.svg)](https://coolprop.org/)
[![Tests](docs/badges/tests.svg)](https://github.com/saeedshaterian/geothermal-hthp-modelling/tree/v0.2.2/tests)
[![DOI](docs/badges/doi.svg)](https://doi.org/10.5281/zenodo.25723552)


**Saeed ShaterianBidgoli**

Petroleum Engineering | Computational Energy Systems Engineering

## Research motivation

My interest in geothermal energy developed from my research on pressure-dependent permeability and porosity in carbonate reservoir rocks.

Changes in reservoir permeability influence the pressure difference required to maintain a given flow rate. In geothermal systems, this relationship also affects the electrical power required to circulate the working fluid.

Industrial heat recovery introduces a further constraint. The temperature of a geothermal resource may be insufficient for an industrial process, even when the available thermal energy is substantial.

I am developing this project to investigate the interaction between geothermal heat supply, industrial high-temperature heat pumps and the electrical demand of the combined system.

The current implementation focuses on refrigerant thermodynamics, vapour compression cycles, discharge phase boundaries and matched operating-condition comparisons. Geothermal hydraulic coupling is the next major development stage.

## Research question

How do geothermal production temperature, hydraulic resistance and reinjection temperature influence the electrical power required to deliver industrial process heat through a high-temperature heat pump?

## Current implementation

The research package currently provides:

- Thermophysical property calculations using CoolProp.
- Saturation-property and Clapeyron consistency analysis.
- Steady-state single-stage vapour compression modelling.
- Compressor discharge phase classification.
- Continuous minimum-superheat boundary calculations.
- Configurable thermal operating envelopes.
- Multi-refrigerant parametric studies.
- Matched operating-condition comparisons.
- Compressor and expansion-valve exergy destruction calculations.
- Reproducible scientific examples and numerical output summaries.
- Automated unit and integration testing.

The geothermal circulation model, detailed heat exchanger design, thermal storage and economic assessment remain under development.

## Scientific verification

| Verification activity | Scope |
|---|---:|
| Saturation states | 333 |
| Clapeyron derivative comparisons | 321 |
| Numerical grid convergence comparisons | 3,708 |
| Multi-refrigerant cycle scenarios | 148,176 |
| Continuous phase-boundary problems | 9,261 |
| End-to-end numerical regression comparisons | 9,951,858 |
| Regression mismatches | 0 |
| Automated tests passed | 1,047 |
| Combined coverage of seven heat-pump modules | 95.93% |
| Scientific figures | 21 |
| Public reproducible examples | 3 |

The numerical verification includes comparisons between alternative CoolProp interfaces, analytical thermodynamic identities, finite-difference convergence studies, historical numerical results and public software interfaces.

These checks establish numerical consistency within the selected thermodynamic property model. They do not constitute independent experimental validation.

## Scientific documentation

The following reports describe the mathematical formulation,
numerical verification and interpretation of the research results.

| Document | Research content |
|---|---|
| [Thermodynamic property verification](docs/thermodynamic_verification.md) | Saturation properties, Clapeyron consistency and numerical convergence |
| [Heat pump methodology](docs/heat_pump_methodology.md) | Refrigerant states, energy balances, electrical demand and phase boundaries |
| [Numerical verification](docs/numerical_verification.md) | Regression evidence, numerical tolerances and classification history |
| [Refrigerant comparison](docs/refrigerant_comparison.md) | Matched operating conditions, performance trade-offs and phase clearance |
| [Reproducibility guide](docs/reproducibility.md) | Example execution, numerical tables and output integrity |
| [Model limitations](docs/limitations.md) | System boundaries, modelling assumptions and engineering constraints |

## Thermodynamic foundation

The initial refrigerant assessment covers three candidate fluids between 30 and 140 degrees Celsius.

| Refrigerant | Critical temperature (°C) | Critical pressure (MPa) |
|---|---:|---:|
| R1233zd(E) | 165.71 | 3.58275 |
| R1336mzz(Z) | 171.35 | 2.90371 |
| R245fa | 153.86 | 3.65100 |

Thermophysical properties are evaluated using CoolProp 8.1.0.

### Clapeyron consistency

The saturation-property verification uses the Clapeyron relation:

$$
\frac{dP_{\mathrm{sat}}}{dT}
=
\frac{h_{fg}}{T(v_g-v_f)}
$$

Three-point and five-point central finite-difference approximations are evaluated over multiple temperature-step sizes.

The maximum relative discrepancy of the five-point approximation on the one-kelvin grid is approximately $5.10 \times 10^{-8}$.

![Saturation pressure](figures/thermodynamics/figure_01_saturation_pressure.png)

![Numerical grid convergence](figures/thermodynamics/figure_05_grid_convergence.png)

Further details are available in the [thermodynamic verification report](docs/thermodynamic_verification.md).

## High-temperature heat pump model

The implemented model represents a steady-state single-stage vapour compression cycle.

The principal refrigerant states are:

1. Compressor suction.
2. Actual compressor discharge.
3. Condenser outlet.
4. Expansion-valve outlet.

An additional isentropic reference discharge state is used to calculate compressor efficiency.

### Compressor model

$$
h_2=h_1+\frac{h_{2s}-h_1}{\eta_{\mathrm{is}}}
$$

The specific compressor work is:

$$
w_{\mathrm{comp}}=h_2-h_1
$$

### Cycle energy balance

$$
q_{\mathrm{evap}}=h_1-h_4
$$

$$
q_{\mathrm{cond}}=h_2-h_3
$$

The expansion process is modelled as isenthalpic:

$$
h_4=h_3
$$

The steady-state cycle energy balance is:

$$
\dot{Q}_{\mathrm{cond}}
=
\dot{Q}_{\mathrm{evap}}
+
\dot{W}_{\mathrm{shaft}}
$$

### Electrical performance

The refrigerant mass flow rate is calculated from the specified heating capacity:

$$
\dot{m}_r=
\frac{\dot{Q}_{\mathrm{cond}}}{h_2-h_3}
$$

The compressor electrical demand includes motor efficiency:

$$
\dot{W}_{\mathrm{electric}}
=
\frac{\dot{W}_{\mathrm{shaft}}}{\eta_{\mathrm{motor}}}
$$

The cycle and electrical coefficients of performance are distinguished:

$$
COP_{\mathrm{cycle}}
=
\frac{\dot{Q}_{\mathrm{cond}}}{\dot{W}_{\mathrm{shaft}}}
$$

$$
COP_{\mathrm{electric}}
=
\frac{\dot{Q}_{\mathrm{cond}}}{\dot{W}_{\mathrm{electric}}}
$$

The electrical COP reported in this study does not include geothermal pumping or auxiliary equipment.

## Reference operating condition

The reference cycle uses R1233zd(E) under the following assumptions.

| Parameter | Value |
|---|---:|
| Heating capacity | 500 kW |
| Source temperature | 80 °C |
| Industrial delivery temperature | 120 °C |
| Evaporation temperature | 60 °C |
| Condensation temperature | 125 °C |
| Suction superheat | 10 K |
| Liquid subcooling | 5 K |
| Compressor isentropic efficiency | 0.75 |
| Motor efficiency | 0.95 |

The source and delivery temperatures define preliminary thermal screening conditions rather than a solved heat exchanger model.

### Reference cycle results

| Quantity | Calculated value |
|---|---:|
| Electrical COP | 3.41494 |
| Cycle COP | 3.59467 |
| Compressor shaft power | 139.095 kW |
| Compressor electrical power | 146.415 kW |
| Evaporator heat absorption | 360.905 kW |
| Condenser heating capacity | 500.000 kW |
| Refrigerant mass flow | 3.66066 kg/s |
| Compressor pressure ratio | 4.44351 |
| Compressor discharge temperature | 133.887 °C |

![Pressure-enthalpy cycle](figures/heat_pumps/figure_07_pressure_enthalpy_cycle.png)

![Temperature-entropy cycle](figures/heat_pumps/figure_08_temperature_entropy_cycle.png)

The compressor path shown in the cycle diagrams is an endpoint guide, not a resolved internal compression trajectory.

## Parametric investigation

The full multi-refrigerant study evaluates the following operating grid.

| Parameter | Range | Levels |
|---|---|---:|
| Evaporation temperature | 40–80 °C | 21 |
| Condensation temperature | 100–150 °C | 21 |
| Compressor isentropic efficiency | 0.60–0.90 | 7 |
| Suction superheat | 5–20 K | 4 |
| Liquid subcooling | 0–15 K | 4 |

The resulting grid contains 49,392 operating combinations per refrigerant and 148,176 cycle scenarios in total.

| Refrigerant | Calculated scenarios | Valid cycles | Preliminary screen accepted |
|---|---:|---:|---:|
| R1233zd(E) | 49,392 | 48,632 | 14,420 |
| R1336mzz(Z) | 49,392 | 24,976 | 3,572 |
| R245fa | 49,392 | 47,432 | 14,076 |
| Total | 148,176 | 121,040 | 32,068 |

All scenarios were calculated without numerical calculation failures. Rejected cycles remain part of the recorded results.

![Electrical COP map](figures/heat_pumps/figure_09_electrical_cop_map.png)

![Normalized local sensitivity](figures/heat_pumps/figure_14_normalized_local_sensitivity.png)

The local sensitivity analysis indicates that evaporation and condensation temperatures have a substantial influence on electrical COP near the reference operating point. These local derivatives should not be interpreted as global sensitivity rankings.

## Compressor discharge phase boundaries

A refrigerant may satisfy the critical-temperature requirement for subcritical condensation while failing the vapour discharge condition at a particular operating point.

The model distinguishes the isentropic reference discharge state from the actual compressor discharge state.

A two-phase isentropic reference state does not automatically imply a two-phase actual discharge state.

The discharge phase boundary is determined from the enthalpy margin:

$$
M_h=h_2-h_g(P_{\mathrm{cond}})
$$

The theoretical saturation boundary corresponds to:

$$
M_h=0
$$

Continuous minimum-superheat boundaries were investigated for 9,261 combinations of refrigerant, evaporation temperature, condensation temperature and compressor efficiency.

### Reference phase boundaries

| Refrigerant | Minimum superheat boundary (K) |
|---|---:|
| R1233zd(E) | 0.1044 |
| R1336mzz(Z) | 13.4258 |
| R245fa | 2.3877 |

At the reference source temperature and a five-kelvin source approach, the maximum permitted suction superheat is 15 K.

This leaves a relatively narrow common operating window for the three refrigerants.

![Minimum superheat maps](figures/heat_pumps/figure_17_minimum_superheat_maps.png)

![Common superheat envelope](figures/heat_pumps/figure_18_common_superheat_envelope.png)

The calculated phase boundary is a thermodynamic threshold, not a manufacturer-approved compressor operating limit.

## Matched refrigerant comparison

Comparisons are restricted to identical operating conditions.

The full parametric investigation identifies:

- 49,392 matched operating points.
- 24,976 points with valid cycles for all three refrigerants.
- 3,572 points satisfying the common preliminary thermal and phase screen.

Within this common screened domain, R1233zd(E) provides the highest electrical COP at all 3,572 matched points.

R1336mzz(Z) provides lower compressor discharge temperatures across the same common domain.

R245fa provides the lowest suction volumetric flow rate at 3,335 of these points.

These results demonstrate why refrigerant assessment should consider multiple performance metrics rather than COP alone.

### Highest electrical COP within the common sampled domain

| Refrigerant | Electrical COP |
|---|---:|
| R1233zd(E) | 3.98689 |
| R1336mzz(Z) | 3.90940 |
| R245fa | 3.84671 |

All three maxima occur at the same sampled operating condition:

- Evaporation temperature: 54 °C.
- Condensation temperature: 125 °C.
- Compressor isentropic efficiency: 0.90.
- Suction superheat: 20 K.
- Liquid subcooling: 15 K.

These are sampled-grid maxima, not verified engineering optima.

![Matched electrical COP](figures/heat_pumps/figure_19_matched_electrical_cop.png)

![Comparative compressor performance](figures/heat_pumps/figure_20_comparative_compressor_performance.png)

R1233zd(E) is retained as the reference refrigerant for the next modelling stage. R1336mzz(Z) remains an alternative candidate, and R245fa is retained as a comparative benchmark.

This modelling decision does not establish commercial refrigerant suitability.

## Preliminary thermal screening

The source-side temperature constraint is expressed as:

$$
T_{\mathrm{source}}-T_{\mathrm{evap}}
-\Delta T_{\mathrm{sh}}
\geq \Delta T_{\mathrm{source,approach}}
$$

The delivery-side constraint is:

$$
T_{\mathrm{cond}}-T_{\mathrm{delivery}}
\geq \Delta T_{\mathrm{delivery,approach}}
$$

A configurable positive clearance from the discharge phase boundary is also applied.

Increasing the required phase clearance reduces the common accepted operating domain.

| Required phase clearance (K) | Common points |
|---|---:|
| 0 | 3,572 |
| 0.5 | 3,276 |
| 1 | 2,988 |
| 2 | 2,432 |
| 3 | 1,976 |
| 5 | 1,388 |

These constraints provide preliminary thermodynamic screening. They do not replace distributed heat exchanger temperature analysis, compressor maps or equipment design.

## Component exergy analysis

The model calculates entropy generation and exergy destruction for the compressor and expansion valve.

For an adiabatic component:

$$
\dot{E}_{D}=T_0\dot{S}_{\mathrm{gen}}
$$

At the reference environment temperature of 298.15 K, the reference cycle produces approximately:

| Component | Exergy destruction |
|---|---:|
| Compressor | 25.716 kW |
| Expansion valve | 25.954 kW |
| Combined | 51.670 kW |

These values represent two-component irreversibility rather than a complete system exergy balance.

## Planned geothermal integration

For a steady geothermal water stream, the available thermal energy is represented by:

$$
\dot{Q}_{\mathrm{geo}}
=
\dot{m}_{\mathrm{geo}}
(h_{\mathrm{prod}}-h_{\mathrm{inj}})
$$

For approximately constant specific heat capacity:

$$
\dot{Q}_{\mathrm{geo}}
\approx
\dot{m}_{\mathrm{geo}}c_p
(T_{\mathrm{prod}}-T_{\mathrm{inj}})
$$

The geothermal pumping demand will be evaluated from the effective hydraulic pressure loss:

$$
\dot{W}_{\mathrm{pump,electric}}
=
\frac{\Delta P\dot{V}}
{\eta_{\mathrm{pump}}\eta_{\mathrm{motor,pump}}}
$$

The intended integrated performance metric is:

$$
COP_{\mathrm{system}}
=
\frac{\dot{Q}_{\mathrm{useful}}}
{\dot{W}_{\mathrm{comp,electric}}
+\dot{W}_{\mathrm{pump,electric}}
+\dot{W}_{\mathrm{aux}}}
$$

The next stage will investigate the relationship between geothermal flow rate, production temperature, reinjection temperature, hydraulic resistance and heat pump electricity consumption.

These geothermal and integrated-system equations describe planned model development rather than completed simulation capabilities.

## Repository structure

| Directory | Purpose |
|---|---|
| `src/geothermal_hthp/thermodynamics` | Thermophysical property calculations |
| `src/geothermal_hthp/heat_pumps` | Cycle and operating-envelope models |
| `src/geothermal_hthp/geothermal` | Planned geothermal modelling |
| `src/geothermal_hthp/heat_exchangers` | Planned exchanger modelling |
| `tests/unit` | Automated unit tests |
| `tests/integration` | End-to-end integration tests |
| `examples` | Reproducible heat-pump examples |
| `scripts` | Thermodynamic reproduction utilities |
| `figures/thermodynamics` | Thermodynamic verification figures |
| `figures/heat_pumps` | Heat-pump research figures |
| `docs` | Scientific documentation |

## Installation

Python 3.12 or later is required.

Create a dedicated virtual environment:

```bash
python -m venv .venv
```

For the recorded Windows Python 3.12 environment:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-lock-windows-py312.txt
python -m pip install --no-deps ".[dev]"
```

For other compatible environments, install the package and development dependencies:

```bash
python -m pip install ".[dev]"
```

The reference scientific calculations use CoolProp 8.1.0.

## Automated verification

```bash
python -I scripts/verify_environment.py
python -m pytest -q
python -m ruff check src tests scripts examples
```

The recorded local verification environment uses Python 3.12.10 on Windows.

## Reproducing the scientific examples

### Refrigerant comparison

```bash
python -I examples/compare_refrigerants.py
```

This example compares the three refrigerants at two suction superheat values and investigates the influence of phase clearance.

### Parametric study

```bash
python -I examples/parametric_study.py
```

The example evaluates 864 cycle scenarios across 288 matched operating points.

To export the complete sampled grid, including rejected cycles:

```bash
python -c "from pathlib import Path; Path('outputs').mkdir(exist_ok=True)"
python -I examples/parametric_study.py --csv outputs/example_study.csv
```

### Independent numerical summary

```bash
python -I examples/summarize_study.py outputs/example_study.csv outputs/example_summary
```

The summary workflow produces:

- Common operating points.
- Phase-clearance sensitivity.
- Individual and common-domain COP maxima.
- A SHA256 reproducibility manifest.

Use fresh output paths to avoid unintended replacement of previous results.

## Reproducing the thermodynamic foundation

```bash
python -I scripts/generate_saturation_dataset.py
python -I scripts/verify_clapeyron.py
python -I scripts/analyse_grid_convergence.py
python -I scripts/generate_thermodynamic_figures.py
python -I scripts/verify_scientific_outputs.py
```

The thermodynamic workflow reproduces eight numerical datasets and six scientific figures.

The heat-pump figures distributed with this repository are reviewed research outputs. Complete public regeneration of figures 07–21 has not yet been verified.

The public heat-pump examples reproduce selected numerical results independently of historical private research files.

## Scientific figures

The complete collection contains 21 scientific figures.

- [Thermodynamic foundation: figures 01–06](figures/thermodynamics)
- [Heat-pump modelling: figures 07–21](figures/heat_pumps)
- [Heat-pump figure integrity manifest](figures/heat_pumps/manifest.json)

## Scientific limitations

The current model assumes steady-state operation, specified component efficiencies, equilibrium refrigerant properties and negligible external heat losses from the refrigerant cycle.

The present implementation does not verify:

- Commercial compressor operating envelopes.
- Detailed heat exchanger pinch constraints.
- Heat exchanger surface area and pressure losses.
- Refrigerant charge, lubricant compatibility or equipment durability.
- Complete geothermal hydraulic and thermal coupling.
- Full-system exergy performance.
- Environmental, regulatory or economic suitability.

Numerical regression and software testing establish consistency of the implementation, not experimental accuracy.

## Development roadmap

| Research stage | Status |
|---|---|
| Thermodynamic property foundation | Completed |
| Vapour compression cycle modelling | Completed |
| Multi-refrigerant parametric investigation | Completed |
| Phase boundaries and preliminary thermal screening | Completed |
| Public software interfaces and automated testing | Completed |
| Geothermal heat recovery and hydraulic modelling | Planned |
| Integrated geothermal and heat-pump system | Planned |
| Detailed heat exchanger modelling | Planned |
| Full-system exergy analysis | Planned |
| Thermal energy storage | Planned |
| Numerical optimisation and techno-economic assessment | Planned |
| Experimental benchmarking | Planned |

## Development history

The development record is maintained in the [project changelog](docs/development/CHANGELOG.md).

## How to cite

If you use this software in your research, please cite the version
used in your calculations.

ShaterianBidgoli, S. (2026). *Geothermal Heat Recovery and Industrial
High-Temperature Heat Pump Modelling* (Version 0.2.2)
[Computer software]. Zenodo.
https://doi.org/10.5281/zenodo.25723553

- [Archived release v0.2.2](https://doi.org/10.5281/zenodo.25723553)
- [All software versions](https://doi.org/10.5281/zenodo.25723552)
- [Machine-readable citation](CITATION.cff)

## Licence and reuse

The [MIT License](LICENSE) covers the project's original Python source code
in `src/`, `scripts/`, `examples/` and `tests/`, including inline code documentation.

Copyright (c) 2026 Saeed ShaterianBidgoli. All rights reserved for the
original scientific text in this README and `docs/`, and for the original
figures in `figures/`. See [documentation and figure rights](LICENSE-DOCUMENTATION).

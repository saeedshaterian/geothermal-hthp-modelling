# Thermodynamic Property Verification

## 1. Purpose

I developed this part of the project to establish a consistent
thermodynamic property interface before implementing the
high-temperature heat pump cycle.

The study examines the saturation behaviour of three candidate
refrigerants and the numerical consistency of their calculated
thermodynamic properties.

The objective is not to select a final refrigerant at this stage.
The results provide the property foundation for subsequent cycle
modelling and engineering comparisons.

## 2. Working fluids and computational environment

The investigated fluids are:

- R1233zd(E)
- R1336mzz(Z)
- R245fa

Thermodynamic properties are evaluated using CoolProp 8.1.0.
The reference implementation uses Python 3.12.10.

The saturation temperature ranges from 30 to 140 degrees Celsius
with a one-kelvin increment. Both saturated liquid and saturated
vapour states are evaluated at each temperature.

This produces 111 temperature states per fluid and 333 saturation
states in total.

## 3. Saturation-property formulation

For a pure fluid at liquid-vapour equilibrium, both phases share
the same saturation temperature and pressure.

The latent heat of vaporisation is defined as

$$
h_{fg}=h_g-h_f
$$

where the subscripts f and g denote saturated liquid and saturated
vapour, respectively.

Specific volume is calculated from density:

$$
v=\frac{1}{\rho}
$$

The reduced pressure and reduced absolute temperature are

$$
P_r=\frac{P_{sat}}{P_c}
$$

$$
T_r=\frac{T}{T_c}
$$

The critical-temperature margin is defined as

$$
\Delta T_c=T_c-T
$$

The implementation rejects unsupported fluids, non-finite
temperatures and temperatures outside the admissible saturation
domain.

## 4. Clapeyron relation

For a pure fluid along its liquid-vapour equilibrium curve,

$$
\frac{dP_{sat}}{dT}
=
\frac{h_{fg}}{T(v_g-v_f)}
$$

Temperature is expressed in kelvin, enthalpy in joules per kilogram
and specific volume in cubic metres per kilogram.

The resulting saturation-pressure derivative is expressed
in pascals per kelvin.

The Clapeyron derivative is compared with finite-difference
approximations of the saturation-pressure curve.

### Three-point central difference

$$
D_3(h)=
\frac{P(T+h)-P(T-h)}{2h}
$$

For a sufficiently smooth pressure function, the leading
truncation error is proportional to the square of the step size.

### Five-point central difference

$$
D_5(h)=
\frac{
-P(T+2h)+8P(T+h)-8P(T-h)+P(T-2h)
}{12h}
$$

The leading truncation error is proportional to the fourth
power of the step size.

Here, h denotes the temperature increment rather than
specific enthalpy.

The common interior grid contains 107 temperatures per fluid,
giving 321 comparison states.

### Relative discrepancy

$$
e_i=
\left|
\frac{D_i-D_{Clapeyron}}{D_{Clapeyron}}
\right|
$$

The five-point method gives a mean relative discrepancy of
approximately 2.86e-9 and a maximum discrepancy of 5.10e-8
on the one-kelvin grid.

No five-point comparison exceeds the provisional numerical
acceptance threshold of 1e-4.

## 5. Numerical convergence

The convergence study evaluates six temperature increments:

| Step index | Temperature increment (K) |
|---|---:|
| 1 | 2 |
| 2 | 1 |
| 3 | 0.5 |
| 4 | 0.25 |
| 5 | 0.125 |
| 6 | 0.0625 |

The comparison includes 103 evaluation temperatures for each
combination of fluid, finite-difference method and step size.

The total number of derivative comparisons is

$$
3 \times 2 \times 6 \times 103 = 3708
$$

The root-mean-square relative discrepancy is

$$
E_{RMS}=
\sqrt{\frac{1}{N}\sum_{i=1}^{N}e_i^2}
$$

The observed convergence order between successive temperature
increments is calculated as

$$
p=
\frac{\ln(E_{coarse}/E_{fine})}
{\ln(h_{coarse}/h_{fine})}
$$

The three-point approximation maintains second-order behaviour
throughout the investigated step sequence.

The five-point approximation exhibits approximately fourth-order
behaviour down to a temperature increment of 0.125 K.

At 0.0625 K, the observed order decreases for all three fluids,
although the RMS discrepancy continues to decrease.

This behaviour is consistent with increasing influence of
floating-point cancellation. The present analysis does not
independently isolate the different sources of numerical error.

A step size of 0.125 K is retained as a practical verification
choice within the tested range.

## 6. Preliminary refrigerant screening

The illustrative operating temperatures are:

| Parameter | Value |
|---|---:|
| Evaporation temperature | 60 degrees Celsius |
| Condensation temperature | 125 degrees Celsius |
| Saturation temperature lift | 65 K |

| Fluid | Evaporation pressure (bar) | Condensation pressure (bar) | Pressure ratio |
|---|---:|---:|---:|
| R1233zd(E) | 3.915 | 17.396 | 4.444 |
| R1336mzz(Z) | 2.447 | 12.204 | 4.988 |
| R245fa | 4.625 | 21.320 | 4.610 |

The three fluids satisfy the critical-temperature requirement
for subcritical condensation at the selected temperature.

These values represent saturation-pressure conditions.
They do not account for component pressure losses, compressor
efficiency, superheating or subcooling.

R1233zd(E) is retained as the initial cycle-modelling reference.
R1336mzz(Z) and R245fa are retained for comparative analysis.

A final refrigerant ranking requires cycle performance,
environmental assessment, equipment constraints and operating
temperature limits.

## 7. Scientific figures

### Figure 01 - Saturation pressure

![Saturation pressure](../figures/thermodynamics/figure_01_saturation_pressure.png)

### Figure 02 - Latent heat

![Latent heat](../figures/thermodynamics/figure_02_latent_heat.png)

### Figure 03 - Saturated densities

![Saturated densities](../figures/thermodynamics/figure_03_saturated_densities.png)

### Figure 04 - Clapeyron consistency

![Clapeyron consistency](../figures/thermodynamics/figure_04_clapeyron_consistency.png)

### Figure 05 - Numerical grid convergence

![Grid convergence](../figures/thermodynamics/figure_05_grid_convergence.png)

### Figure 06 - Observed convergence order

![Observed order](../figures/thermodynamics/figure_06_observed_order.png)

PNG and SVG versions of all six figures are included in the
repository.

## 8. Public reproduction

The public reproduction sequence is:

1. `scripts/generate_saturation_dataset.py`
2. `scripts/verify_clapeyron.py`
3. `scripts/analyse_grid_convergence.py`
4. `scripts/generate_thermodynamic_figures.py`

The numerical outputs are:

| Dataset | Rows |
|---|---:|
| saturation_properties.csv | 333 |
| clapeyron_verification.csv | 321 |
| clapeyron_summary.csv | 3 |
| refrigerant_screening.csv | 3 |
| grid_convergence_details.csv | 3708 |
| grid_convergence_summary.csv | 36 |
| observed_convergence_orders.csv | 30 |
| signed_error_diagnostics.csv | 36 |

The historical research workflow also contains three supplementary
saturation-property summary tables. These are not currently
distributed as separate outputs of the public reproduction scripts.

Repeated execution in the reference Windows environment has
demonstrated deterministic numerical and graphical output.

Byte-identical results across different operating systems,
font libraries and property model versions are not assumed.

## 9. Scope and limitations

The Clapeyron comparison evaluates consistency between
thermodynamic quantities obtained from the same underlying
property model.

It is not an independent comparison with experimental
saturation-pressure measurements.

The finite-difference convergence analysis verifies numerical
behaviour within the selected temperature and step-size ranges.

The present study does not establish compressor performance,
heat exchanger feasibility, refrigerant safety, equipment
compatibility or integrated geothermal heat pump efficiency.

These questions will be addressed in subsequent modelling stages.

## 10. Software reference

Bell, I. H., Wronski, J., Quoilin, S., and Lemort, V. (2014).
Pure and pseudo-pure fluid thermophysical property evaluation
and the open-source thermophysical property library CoolProp.
Industrial & Engineering Chemistry Research, 53(6), 2498-2508.

https://doi.org/10.1021/ie4033999

CoolProp documentation: https://coolprop.org/

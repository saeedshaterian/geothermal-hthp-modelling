# From heat demand to compressor electricity

The model fixes condenser duty and solves for refrigerant flow. At a given operating point, a change in duty rescales the flow and power. The model holds efficiencies constant, so it cannot predict part-load degradation.

## State construction

The [property verification study](thermodynamic_verification.md) covers saturation properties. The [cycle solver](../src/geothermal_hthp/heat_pumps/cycle.py) uses the CoolProp HEOS backend with SI units. Temperatures entered in °C are converted to kelvin for property calls. Superheat and subcooling are temperature differences in K.

Let $P_e$ and $P_c$ denote saturation pressures at the evaporation and condensation temperatures. The model neglects pressure drops.

| State | Specified quantities | Purpose |
|---|---|---|
| 1 | $P_e$, suction temperature $T_e+SH$ | Suction enthalpy, entropy and density |
| 2s | $P_c$, entropy $s_1$ | Isentropic work reference |
| 2 | $P_c$, calculated discharge enthalpy | Actual discharge phase and temperature |
| 3 | $P_c$, liquid temperature $T_c-SC$ | At zero subcooling use saturated liquid |
| 4 | $P_e$, enthalpy $h_3$ | Expansion outlet quality |

The isentropic efficiency sets the target enthalpy for the pressure–enthalpy property calculation.

$$
h_{2,*}=h_1+\frac{h_{2s}-h_1}{\eta_{is}}
$$

State 2s can lie inside the saturation dome even when state 2 lies in the vapour region. The model checks the actual discharge separately. The [cycle diagram](../figures/heat_pumps/figure_07_pressure_enthalpy_cycle.png) connects the actual compressor endpoints as a visual guide.

## Worked energy balance

With specific enthalpies in kJ/kg and condenser duty in kW,

$$
\dot m=\frac{\dot Q_c}{h_2-h_3},\qquad
\dot W_s=\dot m(h_2-h_1),\qquad
\dot Q_e=\dot m(h_1-h_4).
$$

For R1233zd(E) at 60 °C evaporation, 125 °C condensation, 10 K superheat, 5 K subcooling and 0.75 isentropic efficiency, the condenser releases 136.5873 kJ/kg. Delivering 500 kW requires 3.66066 kg/s.

| Energy flow | kW |
|---|---:|
| Evaporator heat input | 360.905 |
| Compressor shaft power | 139.095 |
| Condenser heat output | 500.000 |
| Electrical input at 0.95 motor efficiency | 146.415 |
| Motor loss | 7.321 |

The refrigerant balance uses shaft power. Motor losses are outside that balance. With this boundary, electrical COP equals motor efficiency times cycle COP, giving 3.41494 versus 3.59467. Values in the table are independently rounded.

For each adiabatic component, the model computes $T_0\dot m(s_{out}-s_{in})$. At 298.15 K the compressor and valve contribute 25.716 and 25.954 kW of exergy destruction respectively. The sum excludes both heat exchangers and the motor.

## Two different screening questions

The [boundary solver](../src/geothermal_hthp/heat_pumps/phase_boundary.py) locates the suction superheat $b$ where the discharge enthalpy reaches saturated vapour enthalpy at $P_c$. If discharge is already vapour at zero suction superheat, the reported lower bound is zero.

1. **Does a window exist?** The source limits superheat to $U=\min(SH_{cap},T_{source}-T_e-\Delta T_{source})$. For requested clearance $c$, the continuous screen requires a positive window $U-b-c>0$ and $T_c-T_{delivery}\geq\Delta T_{delivery}$.
2. **Does a sampled point pass?** The [discrete screen](../src/geothermal_hthp/heat_pumps/screening.py) requires a completed valid cycle, vapour discharge, a resolved boundary, acceptable thermal approaches and $0<SH\leq U$. It requires both $SH-b>0$ and $SH-b\geq c$. Equality at a positive clearance can therefore pass for an individual sample even when the remaining window has zero width.

Explicit thermal settings override settings carried by the cycle record. When no design is supplied, the screen reads the approaches from the record and uses 5 K for each missing approach.

See [matched comparisons](refrigerant_comparison.md) and [model limits](limitations.md).

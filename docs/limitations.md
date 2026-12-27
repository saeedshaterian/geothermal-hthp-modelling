# Interpreting the model results

The model answers a conditional question. Given evaporation and condensation temperatures, component efficiencies and a heating load, how much compressor electricity would the modelled refrigerant cycle require?

## What a screening result means

| Observation | Supported interpretation | Evidence still needed |
|---|---|---|
| Calculation completed | The solver returned a result | Check the cycle and screening flags before ranking |
| Actual discharge is vapour | The calculated outlet lies in the vapour region | Internal compression path, lubricant behaviour and operating map |
| Thermal approaches pass | The selected endpoint temperature differences meet the specified limits | Stream temperatures along both exchangers, pinch, pressure losses and area |
| Highest sampled COP | The fluid leads on a stated set of matched inputs | Off-design efficiency, equipment constraints and finer sampling |
| Small numerical residual | The calculation satisfies a specified numerical check | Measurements with uncertainty estimates |

A two-phase reference discharge and a two-phase actual discharge have different implications. The first is a state used in the efficiency calculation. The second fails the model's vapour endpoint criterion. The model cannot rule out condensation along a compressor trajectory from endpoint data alone.

## System boundary

At the reference point, 146.415 kW supplies the compressor motor for 500 kW of condenser heat. If the same load required an additional 20 kW of pumping and auxiliary electricity, the illustrative system COP would fall from 3.415 to approximately 3.005. The 20 kW value is hypothetical. The package does not yet calculate well hydraulics or reinjection constraints.

The source temperature alone cannot establish that the evaporator can obtain 360.905 kW. A coupled calculation would need a geothermal mass flow, production and reinjection enthalpies, hydraulic losses and a heat exchanger model.

## Interpreting rankings and figures

- The grid weights sampled settings equally. Acceptance fractions describe coverage of those settings, not operating hours or reliability.
- The common domain can change when a fluid is added or a clearance is tightened. Compare results only after identifying the domain and denominator.
- The saturation-temperature Carnot reference does not account for finite stream temperature changes. The two-component exergy estimate excludes heat exchangers and auxiliaries.
- Earlier sensitivity figures retain the screening policy used when they were produced. See the [classification history](numerical_verification.md) before comparing counts with the current API.
- Refrigerant charge, safety requirements, environmental impacts, costs and commercial availability remain outside the ranking.

For the underlying equations see [methodology](heat_pump_methodology.md). For the reported sample sizes see [matched comparisons](refrigerant_comparison.md).

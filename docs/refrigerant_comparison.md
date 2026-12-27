# Comparing refrigerants at matched conditions

For a fixed 500 kW heating load, a higher electrical COP implies a lower compressor electricity demand. Each fluid can reach its own maximum at a different operating point. To isolate the effect of fluid choice, the comparison uses only settings accepted for every fluid.

## Why the baseline excludes one fluid

At 60 °C evaporation, 125 °C condensation and 0.75 compressor efficiency, the 80 °C source and 5 K source approach allow up to 15 K of suction superheat.

| Fluid | Boundary (K) | Screen at 10 K | Electrical COP at 15 K |
|---|---:|---|---:|
| R1233zd(E) | 0.1044 | Pass | 3.4639 |
| R1336mzz(Z) | 13.4258 | Reject | 3.3388 |
| R245fa | 2.3877 | Pass | 3.2703 |

At 10 K, the calculated R1336mzz(Z) discharge quality is 0.96205, corresponding to approximately 3.80% liquid by mass. At 15 K all three pass, but the narrowest clearance is only 1.5742 K. Requiring 2 K removes this point from the comparison.

[Minimum superheat maps](../figures/heat_pumps/figure_17_minimum_superheat_maps.png) · [Common envelope](../figures/heat_pumps/figure_18_common_superheat_envelope.png)

## Two grids, two denominators

The full grid contains 21 evaporation temperatures, 21 condensation temperatures, seven efficiencies, four superheats and four subcooling levels. The public example samples 4 × 3 × 2 × 4 × 3 settings per fluid.

| Required clearance (K) | Full grid, 49,392 points | Example, 288 points |
|---:|---:|---:|
| 0 | 3,572 | 21 |
| 0.5 | 3,276 | 15 |
| 1 | 2,988 | 15 |
| 2 | 2,432 | 12 |
| 3 | 1,976 | 12 |
| 5 | 1,388 | 3 |

Each count represents operating points shared by three fluids. The separate continuous analysis found 798 eligible combinations out of 3,087. It searches for a superheat window at each temperature and efficiency combination, so it has a different denominator.

## Electrical COP maxima

| Fluid | Full individual | Example individual | Common maximum on both grids |
|---|---:|---:|---:|
| R1233zd(E) | 5.29021 | 5.29021 | 3.98689 |
| R1336mzz(Z) | 3.90940 | 3.90940 | 3.90940 |
| R245fa | 4.87498 | 4.41321 | 3.84671 |

All three shared-domain maxima occur at 54 °C evaporation, 125 °C condensation, 0.90 efficiency, 20 K superheat and 15 K subcooling. The smaller grid omits the 0.85 efficiency level at which R245fa attained its full individual maximum. Agreement on the shared maxima therefore gives no guarantee that a reduced grid captures other extrema.

## Trade-offs across all 3,572 common points

R1233zd(E) had the highest electrical COP at every point. Its median paired advantage was 6.34% over R1336mzz(Z) and 8.16% over R245fa, calculated as 100 times the COP gain divided by the comparator fluid's COP. The generic API instead reports each row relative to the configured reference fluid. Changing the denominator changes the percentage.

R1336mzz(Z) had the lowest discharge temperature throughout. R245fa had the lowest suction volume flow at 3,335 points, with R1233zd(E) lowest at the remaining 237. These rankings describe the sampled domain under the [model assumptions](limitations.md).

[Matched COP](../figures/heat_pumps/figure_19_matched_electrical_cop.png) · [Performance trade-offs](../figures/heat_pumps/figure_21_multirefrigerant_tradeoffs.png)

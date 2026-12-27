# Numerical verification of the heat pump model

The recorded Windows run used Python 3.12.10 and CoolProp 8.1.0. The checks address different failure modes. Agreement between two interfaces to the same property backend cannot establish experimental accuracy.

## Evidence by calculation stage

| Check | Recorded result | Interpretation |
|---|---:|---|
| Reference cycle reconstruction | 61 numerical comparisons and 5 phase matches | Separate calculation using AbstractState |
| Three-fluid reference calculation | 216/216 comparisons | Reproduced the two-phase discharge for R1336mzz(Z) |
| Continuous boundary search | 6,263 interior roots and 2,998 zero lower bounds | 9,261 fluid and operating-condition combinations |
| Discrete discharge cross-check | 37,044 phase matches | Four superheats per boundary problem, with subcooling held outside the compressor calculation |
| Full cycle calculation | 148,176 completed, 0 calculation failures | Includes 27,136 rejected cycles |

The largest absolute enthalpy residual among the resolved roots was approximately $3.32\times10^{-6}$ J/kg. This is a root residual, not an uncertainty estimate for the predicted temperature.

## End-to-end regression

| Stage | Field comparisons |
|---|---:|
| Cycle | 6,075,216 |
| Phase boundary | 166,698 |
| Screening | 3,259,872 |
| Matched metrics | 450,072 |
| **Total** | **9,951,858** |

The final run reported zero mismatches. The total includes numeric, categorical, Boolean and missing-value comparisons. The historical regression used relative and absolute tolerances of 1e-8 and 1e-7 for approximate numeric comparisons. Physical checks in the solver use separate, quantity-specific thresholds.

The run also checked 825,132 direct comparison API fields and 132 streaming fields. These checks overlap the scientific results above. Counting them as additional independent experiments would overstate the evidence.

## Why the historical counts changed

An earlier R1233zd(E) analysis accepted 48,280 endpoints and screened 14,396 cycles. The current model accepts 48,632 and screens 14,420. The original 14,784 input-eligible points precede endpoint filtering.

Reconstruction traced 352 changed endpoint classifications to 88 compressor states repeated across four subcooling levels. The largest discrepancy between target and recovered discharge enthalpy was 0.0005571 J/kg. The largest absolute recovered efficiency error was 1.81e-8. The current solver checks this error against 1e-7. The historical and current compressor work values agreed for those cases.

A separate reporting bug produced 10,716 discrepancies when a regression calculation formed percentage changes from Celsius temperatures. The comparison API leaves the percentage empty and preserves the signed temperature difference. A later configuration check identified 27 incorrect screening decisions when implicit thermal settings were used. After correction, all 6,264 diagnostic comparisons agreed across 108 scenarios.

## Public tests

The recorded suite passed 1,047 tests, including 19 [pipeline tests](../tests/integration/test_heat_pump_pipeline.py). Combined statement and branch coverage was 95.93% for the seven heat pump modules. This percentage excludes other package areas.

Follow the [reproduction guide](reproducibility.md) to run the public tests. The historical regression depended on archived reference tables beyond the public examples.

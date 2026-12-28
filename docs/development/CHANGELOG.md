# Development history

## 0.2.2

- Check the installed package version against the version in `pyproject.toml`
  during continuous integration. The previous check expected 0.2.0.
- Retain the electrical COP regression check and its original tolerance.
- Update the package version, software citation and release badge.

## 0.2.1

- Added software citation metadata and standardised the author's name.
- Licensed the original Python code under MIT and documented separate
  rights for the scientific documentation and figures.
- Updated build metadata to use an SPDX licence expression.
- Added README badges for verification, release and software information.
- Retained the cycle model, numerical tolerances and runtime dependency pins from 0.2.0.

## 0.2.0 - 2026-12-27

### Heat pump modelling

- Modelled single-stage vapour compression for R1233zd(E), R1336mzz(Z) and R245fa.
- Added discharge phase boundaries, configurable thermal approaches, batch calculations and matched comparisons.
- Distinguished compressor electrical input from shaft power and excluded auxiliary loads from electrical COP.

### Verification and examples

- Preserved default screening decisions across 148,176 cycles after correcting custom approach propagation.
- Rejected mixed operating conditions and omitted relative Celsius differences.
- Added three runnable examples, five technical reports and figures 07–21.
- Recorded 1,047 passing tests and 95.93% combined coverage for seven heat pump modules on Windows.
- Extended continuous integration to exercise all three examples.

The screening results do not establish equipment feasibility or experimental accuracy.

## 0.1.0 development baseline

### Research infrastructure

- Established the Python package structure for geothermal
  heat recovery and industrial heat pump modelling.
- Created an isolated Python 3.12 environment.
- Recorded the scientific computing dependencies.
- Verified offline dependency resolution.
- Configured package discovery, Pytest, Ruff and coverage settings.

### Thermodynamic property assessment

- Evaluated critical properties for six working fluids.
- Checked selected liquid water and saturation properties.
- Verified temperature reconstruction from pressure and enthalpy.
- Examined saturation pressure behaviour and latent heat.
- Introduced preliminary critical-temperature screening for
  high-temperature heat pump working fluids.

### Automated verification

- Implemented 40 parametrised and individual thermodynamic tests.
- Verified consistency between candidate and public test files.
- Added a public environment verification utility.
- Checked execution from different working directories.

### Documentation

- Defined the engineering problem and research objectives.
- Documented the intended geothermal and heat pump energy balances.
- Distinguished preliminary numerical verification from
  experimental model validation.
- Documented the current implementation and planned research stages.

### Saturation-property modelling and numerical verification

- Implemented a reusable saturation-property interface for three
  candidate high-temperature heat pump refrigerants.
- Generated 333 saturation states between 30 and 140 degrees Celsius.
- Verified 321 saturation-pressure derivatives against the
  Clapeyron relation.
- Completed 3,708 finite-difference convergence comparisons.
- Evaluated 36 statistical groups and 30 observed convergence orders.
- Expanded the automated thermodynamic test suite from 40 to 122 cases.

### Public scientific reproduction

- Added public saturation-property, Clapeyron verification,
  numerical convergence and scientific figure generation scripts.
- Reproduced eight numerical datasets without historical private inputs.
- Generated and reviewed six scientific figures in PNG and SVG formats.
- Verified deterministic execution in the reference environment.
- Preserved the distinction between numerical verification and
  independent experimental validation.

### Scientific documentation

- Updated the README with the implemented research methodology.
- Added a detailed thermodynamic verification report.
- Documented numerical convergence, preliminary refrigerant
  screening and modelling limitations.
- Included the reviewed scientific figures in the public repository.

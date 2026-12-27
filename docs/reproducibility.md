# Reproducing the heat pump examples

Start at the repository root with Python 3.12. The reference run used Windows, Python 3.12.10 and CoolProp 8.1.0. Follow the [installation instructions](../README.md#installation) before running the examples. The commands below use the Windows virtual environment directly so that another active interpreter cannot select a different property backend.

## Run both studies and rebuild the tables

Open PowerShell at the repository root. The following block creates a fresh temporary directory on each run and stops on a failed Python command.

```powershell
$ErrorActionPreference = "Stop"
$Python = (Resolve-Path ".\.venv\Scripts\python.exe").Path
$Run = Join-Path ([IO.Path]::GetTempPath()) ("hthp-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $Run | Out-Null
$Csv = Join-Path $Run "cycles.csv"
$Tables = Join-Path $Run "tables"

& $Python -I examples/compare_refrigerants.py
if ($LASTEXITCODE -ne 0) { throw "Comparison failed" }
& $Python -I examples/parametric_study.py --csv $Csv
if ($LASTEXITCODE -ne 0) { throw "Grid calculation failed" }
& $Python -I examples/summarize_study.py $Csv $Tables
if ($LASTEXITCODE -ne 0) { throw "Summary failed" }

$Manifest = Get-Content (Join-Path $Tables "manifest.json") -Raw | ConvertFrom-Json
if ((Get-FileHash $Csv).Hash -ne $Manifest.source_sha256) { throw "CSV changed" }
if ((Get-FileHash examples/summarize_study.py).Hash -ne $Manifest.script_sha256) {
    throw "Summary script changed"
}
foreach ($Name in "maxima.csv", "common_points.csv", "clearance.csv") {
    $Hash = (Get-FileHash (Join-Path $Tables $Name)).Hash
    if ($Hash -ne $Manifest.table_sha256.$Name) { throw "Mismatch in $Name" }
}
Import-Csv (Join-Path $Tables "maxima.csv") | Format-Table
Write-Output $Run
```

The CSV writer requires an unused filename and an existing parent directory. Leave the tables directory absent so the summary can create it. With an existing CSV, run the summary alone using standard Python. It reads stored decisions and reconstructs the comparisons without calling CoolProp.

## Expected results

| Output | Expected content |
|---|---|
| cycles.csv | 864 rows including rejected cycles, 288 per fluid |
| common_points.csv | 21 shared settings, minimum clearance and electrical COP for each fluid |
| clearance.csv | Six clearance levels with counts 21, 15, 15, 12, 12 and 3 |
| maxima.csv | Three rows with both individual and shared-domain maxima |
| manifest.json | SHA256 digests for the CSV, summary script and three tables |

The [summary script](../examples/summarize_study.py) checks this particular grid and its reference values. Changing the grid requires a separate set of expectations. A hash comparison against a newly generated manifest detects subsequent file changes. Numerical agreement with the recorded results is checked separately.

## Check the implementation

```powershell
& $Python -m pytest -q
& $Python -m ruff check src tests scripts examples
```

The [pipeline tests](../tests/integration/test_heat_pump_pipeline.py) use a small grid and real refrigerant properties. The [full regression record](numerical_verification.md) describes a larger comparison against historical data. These examples reproduce selected results. They do not regenerate every research figure or the archived regression inventory.

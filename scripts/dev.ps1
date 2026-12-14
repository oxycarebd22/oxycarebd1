param([Parameter(Mandatory=$true)][ValidateSet("test","lint","run")][string]$Task)
$Root = Split-Path $ParentPath -Parent 2>$null
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Py = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Py)) { $Py = "python" }
Push-Location $Root
try {
  switch ($Task) {
    "test" { & $Py -m pytest backend/tests -q; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
    "lint" { & $Py -m ruff check backend scripts; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
    "run"  { & $Py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --app-dir backend }
  }
} finally { Pop-Location }

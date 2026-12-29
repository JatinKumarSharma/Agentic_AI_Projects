# Start PVSE Studio locally on Windows.
#   -Desktop      open the PVSE Studio desktop window (Electron starts the engine itself)
#   -OpenBrowser  engine API on :8000 and the web UI on :3000, opened in the default browser
param([switch]$OpenBrowser, [switch]$Desktop)
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Py = $env:PVSE_PYTHON
if (-not $Py) {
  foreach ($candidate in @("$Root\.venv\Scripts\python.exe", "$Root\.venv\bin\python")) {
    if (Test-Path $candidate) { $Py = $candidate; break }
  }
}
if (-not $Py) { $Py = "python" }

$ApiPort = if ($env:PVSE_API_PORT) { $env:PVSE_API_PORT } else { "8000" }
$UiPort = if ($env:PVSE_UI_PORT) { $env:PVSE_UI_PORT } else { "3000" }

if (-not (Test-Path "$Root\pvse-studio\node_modules")) {
  Write-Host "Installing studio UI packages..."
  npm --prefix "$Root\pvse-studio" install --no-audit --no-fund
  if ($LASTEXITCODE -ne 0) { throw "npm install failed in pvse-studio" }
}
if (-not (Test-Path "$Root\renderer\dist\render-worker.js")) {
  Write-Host "Installing and building the video renderer..."
  Push-Location "$Root\renderer"
  try {
    npm install --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw "npm install failed in renderer" }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build failed in renderer" }
  } finally {
    Pop-Location
  }
}

if ($Desktop) {
  if (-not (Test-Path "$Root\pvse-studio\dist\main\index.js") -or -not (Test-Path "$Root\pvse-studio\dist\renderer\index.html")) {
    Write-Host "Building the PVSE Studio desktop app..."
    npm --prefix "$Root\pvse-studio" run build:main
    if ($LASTEXITCODE -ne 0) { throw "npm run build:main failed in pvse-studio" }
    npm --prefix "$Root\pvse-studio" run build:web
    if ($LASTEXITCODE -ne 0) { throw "npm run build:web failed in pvse-studio" }
  }
  $Electron = Join-Path "$Root\pvse-studio\node_modules\.bin\electron.cmd"
  if (-not (Test-Path $Electron)) { throw "Electron is not installed; run npm install in pvse-studio" }
  $env:PVSE_ROOT = $Root
  $env:PVSE_API_PORT = $ApiPort
  Write-Host "Opening PVSE Studio..."
  Push-Location "$Root\pvse-studio"
  try {
    & $Electron "."
    exit $LASTEXITCODE
  } finally {
    Pop-Location
  }
}

$api = $null
$browserJob = $null

try {
  $apiUrl = "http://127.0.0.1:$ApiPort/api/v1/health"
  $ready = $false
  try {
    Invoke-RestMethod $apiUrl -TimeoutSec 1 | Out-Null
    $ready = $true
    Write-Host "Engine API is already running on http://127.0.0.1:$ApiPort."
  } catch {
    Write-Host "Starting engine API on http://127.0.0.1:$ApiPort ..."
    $api = Start-Process -FilePath $Py `
      -ArgumentList @("-m", "uvicorn", "pvse.api.main:app", "--host", "127.0.0.1", "--port", $ApiPort) `
      -WorkingDirectory $Root -PassThru -WindowStyle Hidden
    for ($i = 0; $i -lt 60; $i++) {
      if ($api.HasExited) { throw "Engine API exited with code $($api.ExitCode)" }
      try {
        Invoke-RestMethod $apiUrl -TimeoutSec 1 | Out-Null
        $ready = $true
        break
      } catch {
        Start-Sleep -Milliseconds 500
      }
    }
  }
  if (-not $ready) { throw "Engine API did not answer on port $ApiPort" }

  if ($OpenBrowser) {
    $browserJob = Start-Job -ScriptBlock {
      param($Url)
      for ($i = 0; $i -lt 120; $i++) {
        try {
          Invoke-WebRequest -UseBasicParsing $Url -TimeoutSec 1 | Out-Null
          Start-Process $Url
          break
        } catch {
          Start-Sleep -Milliseconds 500
        }
      }
    } -ArgumentList "http://127.0.0.1:$UiPort"
    Write-Host "Opening http://127.0.0.1:$UiPort in your browser when the studio is ready (Ctrl+C stops both servers)."
  } else {
    Write-Host "Open http://127.0.0.1:$UiPort in your browser (Ctrl+C stops both servers)."
  }
  $env:PVSE_API_URL = "http://127.0.0.1:$ApiPort"
  npm --prefix "$Root\pvse-studio" run dev -- --host 127.0.0.1 --port $UiPort --strictPort
} finally {
  if ($browserJob) {
    Stop-Job -Job $browserJob -ErrorAction SilentlyContinue
    Remove-Job -Job $browserJob -Force -ErrorAction SilentlyContinue
  }
  if ($api -and -not $api.HasExited) {
    Stop-Process -Id $api.Id -Force -ErrorAction SilentlyContinue
  }
}

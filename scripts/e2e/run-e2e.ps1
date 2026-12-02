<#
.SYNOPSIS
  Launch a fresh headless Edge and drive WASSEL CARE over the DevTools protocol (scripts/e2e/cdp-driver.mjs).

.DESCRIPTION
  Needs the stack running: API on :8000, PWA on :5173 (npm run dev, proxies /api), Ollama on :11434.
  -Flows replays flow files and writes e2e-artifacts/qa/report-<flow>.json + screenshots.
  -Serve keeps the session open: POST a JSON array of actions to http://127.0.0.1:9400/run,
  GET /errors for every console/network error so far, GET /quit to stop (the browser is then closed).

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Flows scripts\e2e\flows\demo.json
.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File scripts\e2e\run-e2e.ps1 -Serve
#>
param(
  [string[]]$Flows = @(),
  [switch]$Serve,
  [int]$CdpPort = 9333,
  [int]$Listen = 9400,
  [string]$Base = 'http://127.0.0.1:5173',
  [string]$Out = 'e2e-artifacts\qa'
)
$ErrorActionPreference = 'Stop'
Set-Location (Resolve-Path (Join-Path $PSScriptRoot '..\..'))
# `powershell -File` passes "a.json,b.json" as one string: split it.
$Flows = @($Flows | ForEach-Object { $_ -split ',' } | Where-Object { $_ })

$edge = Get-ChildItem 'C:\Program Files (x86)\Microsoft\EdgeCore' -Directory -ErrorAction SilentlyContinue |
  Sort-Object { [version]$_.Name } -Descending |
  ForEach-Object { Join-Path $_.FullName 'msedge.exe' } |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $edge) { $edge = 'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe' }

$userDir = Join-Path $env:TEMP ('wassel-e2e-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
$browser = Start-Process -FilePath $edge -PassThru -WindowStyle Hidden -ArgumentList @(
  '--headless', "--remote-debugging-port=$CdpPort", '--remote-allow-origins=*', "--user-data-dir=$userDir",
  '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--lang=fr-FR', 'about:blank')

$deadline = (Get-Date).AddSeconds(20)
while ($true) {
  try { Invoke-RestMethod "http://127.0.0.1:$CdpPort/json/version" -TimeoutSec 2 | Out-Null; break }
  catch { if ((Get-Date) -gt $deadline) { throw "Edge did not open the DevTools port $CdpPort" }; Start-Sleep -Milliseconds 300 }
}

$code = 0
try {
  if ($Serve) {
    node scripts\e2e\cdp-driver.mjs serve --cdp $CdpPort --listen $Listen --base $Base --out $Out
  } else {
    node scripts\e2e\cdp-driver.mjs run --cdp $CdpPort --base $Base --out $Out @Flows
    $code = $LASTEXITCODE
  }
} finally {
  taskkill /PID $browser.Id /T /F 2>$null | Out-Null
  Remove-Item -Recurse -Force $userDir -ErrorAction SilentlyContinue
}
exit $code

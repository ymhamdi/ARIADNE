<#
.SYNOPSIS
  Start the local Ollama server used by WASSEL CARE and check that the configured model is present.

.DESCRIPTION
  Uses the portable copy in .tools\ollama (models in .tools\ollama-models) when it exists,
  otherwise an installed `ollama` from PATH. Does nothing if a server already answers.

.EXAMPLE
  .\scripts\start-ollama.ps1              # start + check llama3.1:8b
  .\scripts\start-ollama.ps1 -Pull        # also download the model if missing (~4.9 GB)
  .\scripts\start-ollama.ps1 -WarmUp      # load the model into memory before a demo
#>
param(
  [string]$Model = $(if ($env:OLLAMA_MODEL) { $env:OLLAMA_MODEL } else { "llama3.1:8b" }),
  [switch]$Pull,
  [switch]$WarmUp
)
$ErrorActionPreference = "Stop"
$repo = Split-Path -Parent $PSScriptRoot
$url = "http://127.0.0.1:11434"

function Test-Ollama {
  try { Invoke-RestMethod "$url/api/version" -TimeoutSec 2 | Out-Null; return $true } catch { return $false }
}

if (Test-Ollama) {
  Write-Host "Ollama already running on $url"
} else {
  $portable = Join-Path $repo ".tools\ollama\ollama.exe"
  if (Test-Path $portable) {
    $exe = $portable
    $env:OLLAMA_MODELS = Join-Path $repo ".tools\ollama-models"
  } else {
    $cmd = Get-Command ollama -ErrorAction SilentlyContinue
    if (-not $cmd) { throw "Ollama not found. Install it from https://ollama.com/download, then run: ollama pull $Model" }
    $exe = $cmd.Source
  }
  $keepAlive = if ($env:OLLAMA_KEEP_ALIVE) { $env:OLLAMA_KEEP_ALIVE } else { "30m" }
  $logDir = Join-Path $repo ".tools"
  New-Item -ItemType Directory -Force -Path $logDir | Out-Null
  $log = Join-Path $logDir "ollama-serve.log"
  $setModels = if ($env:OLLAMA_MODELS) { "set `"OLLAMA_MODELS=$($env:OLLAMA_MODELS)`" && " } else { "" }
  # cmd.exe sets the environment and redirects the log. The process is created through WMI so it is
  # detached from the calling terminal/session (it keeps running when that session ends) and never
  # holds the caller's output pipe open.
  $cmdLine = "cmd.exe /s /c `"$setModels" +
    "set `"OLLAMA_HOST=127.0.0.1:11434`" && set `"OLLAMA_KEEP_ALIVE=$keepAlive`" && " +
    "`"$exe`" serve > `"$log`" 2>&1`""
  try {
    $created = Invoke-CimMethod -ClassName Win32_Process -MethodName Create `
      -Arguments @{ CommandLine = $cmdLine; CurrentDirectory = $repo }
    if ($created.ReturnValue -ne 0) { throw "Win32_Process.Create returned $($created.ReturnValue)" }
  } catch {
    Write-Host "Detached start unavailable ($($_.Exception.Message)); starting as a child process."
    Start-Process -FilePath "cmd.exe" -ArgumentList ($cmdLine -replace '^cmd\.exe ', '') -WindowStyle Hidden
  }
  for ($i = 0; $i -lt 60 -and -not (Test-Ollama); $i++) { Start-Sleep -Seconds 1 }
  if (-not (Test-Ollama)) { throw "Ollama did not start - see $log" }
  Write-Host "Ollama started on $url (log: .tools\ollama-serve.log)"
}

$names = @((Invoke-RestMethod "$url/api/tags").models | ForEach-Object { $_.name })
if ($names -notcontains $Model) {
  if (-not $Pull) {
    Write-Host "Model $Model is missing. Run: .\scripts\start-ollama.ps1 -Pull   (or: ollama pull $Model)"
    exit 1
  }
  Write-Host "Pulling $Model (this can take a while)..."
  $body = @{ model = $Model; stream = $false } | ConvertTo-Json
  Invoke-RestMethod -Method Post -Uri "$url/api/pull" -Body $body -ContentType "application/json" -TimeoutSec 7200 | Out-Null
}
Write-Host "Model $Model is available."

if ($WarmUp) {
  $body = @{ model = $Model; prompt = "OK"; stream = $false; options = @{ num_predict = 1 } } | ConvertTo-Json
  $t = Measure-Command { Invoke-RestMethod -Method Post -Uri "$url/api/generate" -Body $body -ContentType "application/json" -TimeoutSec 600 | Out-Null }
  Write-Host ("Model loaded in {0:N1} s (kept in memory for OLLAMA_KEEP_ALIVE)." -f $t.TotalSeconds)
}

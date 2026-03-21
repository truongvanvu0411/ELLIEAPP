param(
  [string]$BindHost = "127.0.0.1",
  [int]$Port = 8002,
  [switch]$ForceRestart
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $repoRoot ".venv\Scripts\python.exe"
$pidFile = Join-Path $repoRoot ".ellie-web.pid"
$stdoutLog = Join-Path $repoRoot "ellie-web.stdout.log"
$stderrLog = Join-Path $repoRoot "ellie-web.stderr.log"

function Get-PortOwnerId {
  param([int]$TargetPort)
  $line = cmd /c "netstat -ano | findstr LISTENING | findstr :$TargetPort"
  if (-not $line) {
    return $null
  }
  $parts = ($line -split "\s+") | Where-Object { $_ }
  return [int]$parts[-1]
}

function Stop-ElliePid {
  param([int]$TargetPid)
  $proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
  if ($proc) {
    Stop-Process -Id $TargetPid -Force
    Start-Sleep -Seconds 1
  }
}

if (-not (Test-Path $pythonExe)) {
  throw "Python venv not found at $pythonExe"
}

if ($ForceRestart -and (Test-Path $pidFile)) {
  $existingPid = [int](Get-Content $pidFile)
  Stop-ElliePid -TargetPid $existingPid
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

if (Test-Path $pidFile) {
  $existingPid = [int](Get-Content $pidFile)
  $existingProcess = Get-Process -Id $existingPid -ErrorAction SilentlyContinue
  $portOwner = Get-PortOwnerId -TargetPort $Port
  if ($existingProcess -and $portOwner -eq $existingPid) {
    Write-Output "Ellie Web is already running at http://$BindHost`:$Port (PID $existingPid)"
    exit 0
  }
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

$portOwner = Get-PortOwnerId -TargetPort $Port
if ($portOwner) {
  try {
    $health = Invoke-WebRequest -UseBasicParsing "http://$BindHost`:$Port/api/health"
    if ($health.StatusCode -eq 200) {
      Set-Content -Path $pidFile -Value $portOwner
      Write-Output "Ellie Web is already running at http://$BindHost`:$Port (PID $portOwner)"
      exit 0
    }
  } catch {
    throw "Port $Port is already in use by PID $portOwner. Stop that process or run with a different -Port."
  }
}

if (Test-Path $stdoutLog) { Remove-Item $stdoutLog -Force }
if (Test-Path $stderrLog) { Remove-Item $stderrLog -Force }

$process = Start-Process -FilePath $pythonExe `
  -ArgumentList "main_web.py", "--host", $BindHost, "--port", "$Port" `
  -WorkingDirectory $repoRoot `
  -RedirectStandardOutput $stdoutLog `
  -RedirectStandardError $stderrLog `
  -PassThru

Start-Sleep -Seconds 3

try {
  $health = Invoke-WebRequest -UseBasicParsing "http://$BindHost`:$Port/api/health"
  if ($health.StatusCode -ne 200) {
    throw "Health check returned status $($health.StatusCode)"
  }
} catch {
  $stderr = if (Test-Path $stderrLog) { Get-Content $stderrLog -Raw } else { "" }
  throw "Ellie Web failed to start on http://$BindHost`:$Port. $stderr"
}

Set-Content -Path $pidFile -Value $process.Id
Write-Output "Ellie Web is running at http://$BindHost`:$Port (PID $($process.Id))"
Write-Output "Stop with: powershell -ExecutionPolicy Bypass -File tools\\stop_web_local.ps1"

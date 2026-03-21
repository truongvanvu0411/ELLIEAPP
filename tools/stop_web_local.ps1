param(
  [int]$Port = 8002
)

$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $repoRoot ".ellie-web.pid"

function Get-PortOwnerId {
  param([int]$TargetPort)
  $line = cmd /c "netstat -ano | findstr LISTENING | findstr :$TargetPort"
  if (-not $line) {
    return $null
  }
  $parts = ($line -split "\s+") | Where-Object { $_ }
  return [int]$parts[-1]
}

function Stop-IfRunning {
  param([int]$TargetPid)
  $proc = Get-Process -Id $TargetPid -ErrorAction SilentlyContinue
  if ($proc) {
    Stop-Process -Id $TargetPid -Force
    Start-Sleep -Seconds 1
    return $true
  }
  return $false
}

$stopped = $false

if (Test-Path $pidFile) {
  $stopped = Stop-IfRunning -TargetPid ([int](Get-Content $pidFile))
  Remove-Item $pidFile -Force -ErrorAction SilentlyContinue
}

$portOwner = Get-PortOwnerId -TargetPort $Port
if ($portOwner) {
  $stopped = (Stop-IfRunning -TargetPid $portOwner) -or $stopped
}

if ($stopped) {
  Write-Output "Stopped Ellie Web on port $Port."
} else {
  Write-Output "No Ellie Web process was running on port $Port."
}

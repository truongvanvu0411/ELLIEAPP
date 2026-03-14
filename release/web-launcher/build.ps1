$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$specPath = Join-Path $PSScriptRoot "EllieWebLauncher.spec"
$distPath = Join-Path $PSScriptRoot "dist"
$workPath = Join-Path $PSScriptRoot "build"
$pythonExe = Join-Path $repoRoot ".venv\\Scripts\\python.exe"

Push-Location $repoRoot
try {
    Write-Host "Building web frontend..."
    Push-Location (Join-Path $repoRoot "web")
    try {
        npm.cmd run build
    }
    finally {
        Pop-Location
    }

    Write-Host "Packaging EllieWebLauncher.exe..."
    & $pythonExe -m PyInstaller --noconfirm --clean --distpath $distPath --workpath $workPath $specPath
}
finally {
    Pop-Location
}

# Reproducible local setup for EquipmentHealth AI Python backend & ML artifacts
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RepoRoot "backend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating Python virtual environment at $VenvDir..."
    python -m venv $VenvDir
}

Write-Host "Installing pinned backend dependencies..."
& $VenvPython -m pip install --upgrade pip
& $VenvPython -m pip install -r (Join-Path $BackendDir "requirements.txt")
& $VenvPython -m pip check

Push-Location $BackendDir
try {
    Write-Host "Acquiring UCI AI4I 2020 dataset..."
    & $VenvPython -m app.ml.acquire_data

    Write-Host "Running leak-free ML training, calibration, and evaluation..."
    & $VenvPython -m app.ml.train

    Write-Host "Initializing SQLite database..."
    & $VenvPython -c "from pathlib import Path; from app.db.database import init_db; init_db(Path('equipment_health.db'))"
}
finally {
    Pop-Location
}

Write-Host "Backend setup complete."

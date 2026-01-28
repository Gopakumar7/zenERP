$ErrorActionPreference = "Stop"

# Ensure we are in the script's directory
Set-Location $PSScriptRoot

# Check if venv exists
if (-not (Test-Path "venv")) {
    Write-Host "Virtual environment not found! Creating..." -ForegroundColor Yellow
    python -m venv venv
    .\venv\Scripts\pip install -e .
}

# Define path to venv python
$VenvPython = ".\venv\Scripts\python.exe"

# Allow src module discovery just in case editable install is acting up
$env:PYTHONPATH = "src"

Write-Host "Running migrations..." -ForegroundColor Cyan
& $VenvPython src\manage.py migrate

Write-Host "Starting ERP Core Server..." -ForegroundColor Green
& $VenvPython src\manage.py runserver

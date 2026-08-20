param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$scriptRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $scriptRoot

Write-Host "?? Starting RAG Chatbot Application..." -ForegroundColor Cyan

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Write-Host "? Docker is not installed or not available in PATH." -ForegroundColor Yellow
    exit 1
}

try {
    & docker info | Out-Null
} catch {
    Write-Host "? Docker is not running. Please start Docker Desktop and try again." -ForegroundColor Yellow
    exit 1
}

$envPath = Join-Path $scriptRoot ".env"
if (-not (Test-Path $envPath)) {
    $exampleEnvPath = Join-Path $scriptRoot "backend/.env.example"
    if (Test-Path $exampleEnvPath) {
        Copy-Item $exampleEnvPath $envPath -Force
        Write-Host "?? Created .env file from .env.example..." -ForegroundColor Yellow
        Write-Host "?? Please edit .env and set your OPENROUTER_API_KEY before continuing." -ForegroundColor Yellow
        Write-Host "   Get a free key at https://openrouter.ai/keys" -ForegroundColor Yellow
        exit 1
    }

    Write-Host "? Could not find backend/.env.example." -ForegroundColor Yellow
    exit 1
}

$envContent = Get-Content $envPath -Raw
if ($envContent -match "REPLACE_ME") {
    Write-Host "? OPENROUTER_API_KEY not configured. Please edit .env and set your API key." -ForegroundColor Yellow
    Write-Host "   Get a free key at https://openrouter.ai/keys" -ForegroundColor Yellow
    exit 1
}

Write-Host "? Configuration OK" -ForegroundColor Green

Write-Host "?? Starting Docker containers (Qdrant + Backend)..." -ForegroundColor Cyan
& docker compose up -d

Write-Host "? Waiting for services to be ready..." -ForegroundColor Cyan
for ($i = 1; $i -le 30; $i++) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 5
        if ($response.StatusCode -eq 200) {
            Write-Host "? Backend is ready!" -ForegroundColor Green
            break
        }
    } catch {
        # Ignore and retry
    }

    if ($i -eq 30) {
        Write-Host "? Backend did not start in time. Check logs: docker compose logs backend" -ForegroundColor Yellow
        exit 1
    }

    Write-Host "  Attempt $i/30..."
    Start-Sleep -Seconds 2
}

function Get-PythonExecutable {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand) {
        try {
            $versionText = & $pythonCommand.Source --version 2>&1
            if ($versionText -match 'Python\s+([0-9]+)\.([0-9]+)') {
                $major = [int]$matches[1]
                $minor = [int]$matches[2]
                if ($major -gt 3 -or ($major -eq 3 -and $minor -ge 11)) {
                    return $pythonCommand.Source
                }
            }
        } catch {
            # ignore and fallback to py launcher
        }
    }

    $pyCommand = Get-Command py -ErrorAction SilentlyContinue
    if (-not $pyCommand) {
        return $null
    }

    $versions = & $pyCommand.Source -0p 2>$null | Select-String '^-V:.*' | ForEach-Object {
        if ($_ -match '^-V:([0-9]+\.[0-9]+)\s+\*(?:\s+(.*))?') {
            [PSCustomObject]@{ Version = [Version]$matches[1]; Path = $matches[2].Trim() }
        }
    }

    if ($versions) {
        return ($versions | Sort-Object Version -Descending | Select-Object -First 1).Path
    }

    return $null
}

function Create-Venv {
    param(
        [string]$PythonPath,
        [string]$VenvPath
    )

    Write-Host "?? Creating virtual environment with $PythonPath" -ForegroundColor Cyan
    & $PythonPath -m venv $VenvPath
}

Write-Host "?? Setting up Python environment for frontend..." -ForegroundColor Cyan
$venvPath = Join-Path $scriptRoot "venv"
$activateScript = Join-Path $venvPath "Scripts/Activate.ps1"

if (-not (Test-Path $activateScript)) {
    if (Test-Path $venvPath) {
        Write-Host "? Existing virtual environment is incomplete; recreating..." -ForegroundColor Yellow
        Remove-Item -Recurse -Force $venvPath
    }

    $pythonExe = Get-PythonExecutable
    if (-not $pythonExe) {
        Write-Host "? Unable to find a usable Python interpreter. Install Python 3.11+ and ensure it is on PATH." -ForegroundColor Yellow
        exit 1
    }

    Create-Venv -PythonPath $pythonExe -VenvPath $venvPath
}

if (-not (Test-Path $activateScript)) {
    Write-Host "? Unable to find virtual environment activation script at $activateScript" -ForegroundColor Yellow
    exit 1
}

. $activateScript

$requirementsPath = Join-Path $scriptRoot "frontend/requirements.txt"
Write-Host "?? Upgrading pip, setuptools, and wheel in the frontend venv..." -ForegroundColor Cyan
& python -m pip install --upgrade pip setuptools wheel | Out-Null

Write-Host "?? Installing frontend requirements..." -ForegroundColor Cyan
& python -m pip install -q -r $requirementsPath

Write-Host ""
Write-Host "? Everything is ready!" -ForegroundColor Green
Write-Host ""
Write-Host "?? Services running:"          
Write-Host "  - Qdrant:   http://localhost:6333"
Write-Host "  - Backend:  http://localhost:8000"
Write-Host ""
Write-Host "?? Starting Streamlit frontend..." -ForegroundColor Cyan
Write-Host "  - Frontend will open in your browser at: http://localhost:8501"
Write-Host ""
Write-Host "To stop everything, run: ./stop.sh"
Write-Host ""

& streamlit run (Join-Path $scriptRoot "frontend/app.py")

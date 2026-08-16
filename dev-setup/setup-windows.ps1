# setup-windows.ps1 — installs uv (if needed) and runs the unit test suite on Windows.
#
# What this DOES verify: every test under tests/unit/ (core, procedural, oop,
# functional) against the real libraries (pymysql, docker-py, rapidfuzz,
# pydantic, cryptography) — none of that was installable in the sandbox this
# codebase was originally built in, so this is the first real check.
#
# What this does NOT verify: the provisioning scripts running for real
# (useradd/usermod/userdel don't exist on Windows), or the Robot Framework
# acceptance suite (needs a real Linux box with Docker and MySQL). See
# dev-setup/setup-pi.sh for that half.
#
# Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File dev-setup\setup-windows.ps1

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Write-Host "uv not found -- installing..." -ForegroundColor Yellow
    powershell -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
    Write-Host ""
    Write-Host "uv installed. Close and reopen this terminal (so PATH picks it up)," -ForegroundColor Yellow
    Write-Host "then re-run this script." -ForegroundColor Yellow
    exit 0
}

Write-Host "== Installing Python dependencies (uv sync) ==" -ForegroundColor Cyan
uv sync

Write-Host ""
Write-Host "== Running unit tests ==" -ForegroundColor Cyan
$layers = "core", "procedural", "oop", "functional"
$anyFailed = $false

foreach ($layer in $layers) {
    Write-Host ""
    Write-Host "--- tests/unit/$layer ---" -ForegroundColor Cyan
    uv run python -m unittest discover -s "tests/unit/$layer" -v
    if ($LASTEXITCODE -ne 0) {
        $anyFailed = $true
    }
}

Write-Host ""
if ($anyFailed) {
    Write-Host "One or more layers failed -- see output above." -ForegroundColor Red
    exit 1
} else {
    Write-Host "All unit tests passed." -ForegroundColor Green
    Write-Host "Next: exercise the provisioning scripts and Robot Framework suite for real" -ForegroundColor Green
    Write-Host "on a real Linux box -- see dev-setup/setup-pi.sh." -ForegroundColor Green
}

# Starts Docker Compose (db + api), ngrok in a new window, optional webhook registration, then API logs in a new window.
# Requires: Docker, docker compose, ngrok on PATH, Python on PATH for register_webhook. .env with BOT_TOKEN at repo root.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

Write-Host ""
Write-Host "=== CRM Feeder: start-dev.ps1 ===" -ForegroundColor Cyan
Write-Host ""

$ngrok = Get-Command ngrok -ErrorAction SilentlyContinue
if (-not $ngrok) {
    Write-Error "ngrok not found on PATH. Install from https://ngrok.com/download and ensure it is on PATH."
}

# --- [1] Docker Compose ---
Write-Host "[1/4] docker compose up -d --build (Postgres + API on port 8000)..." -ForegroundColor Yellow
docker compose up -d --build
if ($LASTEXITCODE -ne 0) {
    Write-Host "[1/4] docker compose failed (exit $LASTEXITCODE)." -ForegroundColor Red
    exit $LASTEXITCODE
}
Write-Host "[1/4] Containers are up. Health check: http://127.0.0.1:8000/health" -ForegroundColor Green
Write-Host ""

# --- [2] ngrok (new window so this script can prompt next) ---
Write-Host "[2/4] Starting ngrok in a NEW window on port 8000..." -ForegroundColor Yellow
Write-Host "      Copy the 'Forwarding' HTTPS URL from that window if you choose to register the webhook." -ForegroundColor DarkGray
Start-Process powershell.exe -WorkingDirectory $Root -ArgumentList @(
    "-NoExit",
    "-NoLogo",
    "-Command",
    "Write-Host 'ngrok - copy HTTPS URL from Forwarding line (base URL only, no path)' -ForegroundColor Cyan; Write-Host ''; ngrok http 8000"
)
Start-Sleep -Seconds 2
Write-Host "[2/4] ngrok window should be open." -ForegroundColor Green
Write-Host ""

# --- [3] Optional: register webhook with Telegram ---
Write-Host "[3/4] Telegram webhook (calls scripts/register_webhook.py if you say yes)..." -ForegroundColor Yellow
$register = Read-Host "Register a NEW webhook URL with Telegram now? (y/N)"
if ($register -eq "y" -or $register -eq "Y") {
    $publicUrl = Read-Host "Paste the public HTTPS base URL only (e.g. https://xxxx.ngrok-free.app)"
    $publicUrl = $publicUrl.Trim()
    if ([string]::IsNullOrWhiteSpace($publicUrl)) {
        Write-Host "[3/4] Empty URL - skipping registration." -ForegroundColor Red
    }
    else {
        $regScript = Join-Path $Root "scripts\register_webhook.py"
        Write-Host "[3/4] Running: python `"$regScript`" `"$publicUrl`"" -ForegroundColor Cyan
        & python $regScript $publicUrl
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[3/4] register_webhook.py exited with code $LASTEXITCODE." -ForegroundColor Red
        }
        else {
            Write-Host "[3/4] Webhook registration finished OK." -ForegroundColor Green
        }
    }
}
else {
    Write-Host "[3/4] Skipped - Telegram keeps your existing webhook URL." -ForegroundColor DarkGray
}
Write-Host ""

# --- [4] API logs ---
Write-Host "[4/4] Opening docker compose logs -f api in a NEW window..." -ForegroundColor Yellow
Start-Process powershell.exe -WorkingDirectory $Root -ArgumentList @(
    "-NoExit",
    "-NoLogo",
    "-Command",
    "docker compose logs -f api"
)
Start-Sleep -Seconds 1
Write-Host "[4/4] Log window should be open." -ForegroundColor Green
Write-Host ""

Write-Host "=== Done (this window is idle) ===" -ForegroundColor Cyan
Write-Host "  - Stack: db + api running (docker compose)"
Write-Host "  - ngrok: separate window (HTTPS tunnel to localhost:8000)"
Write-Host "  - Logs:  separate window (API stdout/stderr)"
Write-Host "  - Stop:  docker compose down   (repo root: $Root)"
Write-Host ""

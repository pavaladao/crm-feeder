#!/usr/bin/env bash
# Same flow as start-dev.ps1: compose up, ngrok (new window on Windows), optional register_webhook, then logs.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo ""
echo "=== CRM Feeder: start-dev.sh ==="
echo ""

command -v ngrok >/dev/null 2>&1 || { echo "ngrok not found on PATH"; exit 1; }

echo "[1/4] docker compose up -d --build (Postgres + API on port 8000)..."
docker compose up -d --build
echo "[1/4] Containers up. Health: http://127.0.0.1:8000/health"
echo ""

echo "[2/4] Starting ngrok (HTTPS URL will appear — use base URL for webhook registration)..."
if command -v powershell.exe >/dev/null 2>&1; then
  if command -v cygpath >/dev/null 2>&1; then
    ROOT_WIN=$(cygpath -w "$ROOT")
  elif command -v wslpath >/dev/null 2>&1; then
    ROOT_WIN=$(wslpath -w "$ROOT")
  else
    ROOT_WIN=""
  fi
  powershell.exe -NoExit -NoLogo -Command "Set-Location -LiteralPath '${ROOT_WIN:-$ROOT}'; Write-Host 'ngrok — copy Forwarding HTTPS URL' -ForegroundColor Cyan; Write-Host ''; ngrok http 8000" &
else
  echo "      Running ngrok in background (stop with: pkill ngrok or find PID)"
  ngrok http 8000 &
fi
sleep 2
echo "[2/4] ngrok window/process started."
echo ""

echo "[3/4] Telegram webhook (optional)"
read -r -p "Register NEW webhook with Telegram now? (y/N): " register
if [[ "$register" == "y" || "$register" == "Y" ]]; then
  read -r -p "Public HTTPS base URL (e.g. https://xxxx.ngrok-free.app): " public_url
  public_url=$(echo "${public_url:-}" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
  if [[ -z "$public_url" ]]; then
    echo "[3/4] Empty URL — skipping registration."
  else
    echo "[3/4] Running: python scripts/register_webhook.py \"$public_url\""
    python "$ROOT/scripts/register_webhook.py" "$public_url"
  fi
else
  echo "[3/4] Skipped — Telegram keeps existing webhook URL."
fi
echo ""

echo "[4/4] Opening API logs..."
if command -v powershell.exe >/dev/null 2>&1; then
  if command -v cygpath >/dev/null 2>&1; then
    ROOT_WIN=$(cygpath -w "$ROOT")
  elif command -v wslpath >/dev/null 2>&1; then
    ROOT_WIN=$(wslpath -w "$ROOT")
  else
    ROOT_WIN=""
  fi
  powershell.exe -NoExit -NoLogo -Command "Set-Location -LiteralPath '${ROOT_WIN:-$ROOT}'; docker compose logs -f api" &
else
  echo "Run in another terminal: cd \"$ROOT\" && docker compose logs -f api"
fi
sleep 1
echo "[4/4] Done (logs in another window if PowerShell is available)."
echo ""
echo "=== Summary ==="
echo "  Stop stack: docker compose down   (from: $ROOT)"
echo ""

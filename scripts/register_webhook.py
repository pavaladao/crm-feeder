"""
Register the public webhook URL with Telegram (run once).

Usage: python scripts/register_webhook.py <PUBLIC_URL>
Example: python scripts/register_webhook.py https://abc123.ngrok-free.app
"""
import sys
import os
from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
TOKEN = os.getenv("BOT_TOKEN", "")

if not TOKEN:
    print("Error: BOT_TOKEN is not set in .env"); sys.exit(1)

BASE = f"https://api.telegram.org/bot{TOKEN}"
PUBLIC_URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else ""

if not PUBLIC_URL:
    print("Usage: python scripts/register_webhook.py <PUBLIC_URL>"); sys.exit(1)

WEBHOOK_URL = f"{PUBLIC_URL}/webhook/{TOKEN}"

r = httpx.post(f"{BASE}/setWebhook", json={
    "url": WEBHOOK_URL,
    "allowed_updates": ["message"],
    "drop_pending_updates": True,
})
print(r.json())

r2 = httpx.get(f"{BASE}/getWebhookInfo")
print(r2.json())

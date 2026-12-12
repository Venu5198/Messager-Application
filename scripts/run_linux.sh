#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$PROJECT_ROOT"

if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "Created .env from .env.example. Update SECRET_KEY before production use."
fi

if [ ! -x ".venv/bin/python" ]; then
  echo "Virtual environment not found at .venv. Create it with: python3 -m venv .venv" >&2
  exit 1
fi

echo "LAN URLs for Android / other devices:"
.venv/bin/python scripts/get_lan_ip.py
echo "Starting LAN Messenger on http://0.0.0.0:8000 ..."
exec .venv/bin/python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000

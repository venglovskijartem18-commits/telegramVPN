#!/bin/bash
# Run TelegramVPN Linux client in an isolated virtual environment
set -euo pipefail

cd "$(dirname "$0")"
VENV=".venv"

if [[ ! -d "$VENV" ]]; then
    echo "Creating virtual environment..."
    python3 -m venv "$VENV"
fi

source "$VENV/bin/activate"
pip install -q -r requirements.txt

# API URL — backend from Podman or local
export VPN_API_URL="${VPN_API_URL:-http://localhost:8000}"

echo "API: $VPN_API_URL"
echo "Get your token from Telegram Bot or admin panel."
echo ""

python telegram_vpn.py

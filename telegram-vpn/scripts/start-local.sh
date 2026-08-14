#!/bin/bash
# Run TelegramVPN locally without containers (dev mode)
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ ! -f .env ]]; then
    cp .env.example .env
fi

set -a
source .env
set +a

VENV=".venv"
if [[ ! -d "$VENV" ]]; then
    python3 -m venv "$VENV"
fi
source "$VENV/bin/activate"

pip install -q -r backend/requirements.txt
pip install -q -r bot/requirements.txt

# Use SQLite-free local postgres URL if postgres not running
if ! pg_isready -h localhost -p 5432 &>/dev/null 2>&1; then
    echo ""
    echo "PostgreSQL not detected on localhost:5432."
    echo "Start only DB+Redis with Podman:"
    echo "  export DOCKER_HOST=unix://\${XDG_RUNTIME_DIR}/podman/podman.sock"
    echo "  podman compose -f docker-compose.dev.yml up -d postgres redis"
    echo ""
    echo "Or install PostgreSQL locally and update DATABASE_URL in .env"
    exit 1
fi

export DATABASE_URL="${DATABASE_URL/postgres:5432/localhost:5432}"
export REDIS_URL="${REDIS_URL/redis:6379/localhost:6379}"
export API_URL="http://localhost:8000"

echo "Starting backend on :8000..."
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
cd ..

sleep 3

echo "Starting Telegram bot..."
cd bot
python main.py &
BOT_PID=$!
cd ..

echo ""
echo "Backend PID: $BACKEND_PID"
echo "Bot PID:     $BOT_PID"
echo "API:         http://localhost:8000/health"
echo ""
echo "Press Ctrl+C to stop."

trap "kill $BACKEND_PID $BOT_PID 2>/dev/null" EXIT
wait

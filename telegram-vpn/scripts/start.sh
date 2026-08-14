#!/bin/bash
# Start TelegramVPN with Podman (rootless) or Docker
set -euo pipefail

cd "$(dirname "$0")/.."
COMPOSE_FILE="${COMPOSE_FILE:-docker-compose.dev.yml}"

if [[ ! -f .env ]]; then
    cp .env.example .env
    echo "Created .env from .env.example — edit it before production use."
fi

# Rootless Podman: expose socket for docker-compose compatibility
if command -v podman &>/dev/null && ! docker info &>/dev/null 2>&1; then
    export DOCKER_HOST="${DOCKER_HOST:-unix://${XDG_RUNTIME_DIR}/podman/podman.sock}"

    if [[ ! -S "${XDG_RUNTIME_DIR}/podman/podman.sock" ]]; then
        echo "Starting Podman API socket..."
        podman system service --time=0 >/dev/null 2>&1 &
        sleep 2
    fi

    echo "Using Podman via DOCKER_HOST=$DOCKER_HOST"
fi

if command -v podman &>/dev/null; then
    echo "Building and starting services ($COMPOSE_FILE)..."
    podman compose -f "$COMPOSE_FILE" up -d --build
elif command -v docker &>/dev/null; then
    docker compose -f "$COMPOSE_FILE" up -d --build
else
    echo "Error: neither podman nor docker found."
    echo "Run local dev instead: bash scripts/start-local.sh"
    exit 1
fi

echo ""
echo "Services:"
echo "  API:         http://localhost:8000"
echo "  Admin panel: http://localhost:3000"
echo "  Health:      http://localhost:8000/health"
echo ""
podman compose -f "$COMPOSE_FILE" ps 2>/dev/null || docker compose -f "$COMPOSE_FILE" ps

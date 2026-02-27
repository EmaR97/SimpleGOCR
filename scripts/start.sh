#!/usr/bin/env bash
set -e
# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."

# Load .env if it exists (more compact)
[ -f ".env" ] && { set -a; source ".env"; set +a; }

# Use env vars with defaults
APP="${APP:-deepseek_local.main:app}"
PORT="${PORT:-8090}"

PROJECT_ROOT="$(pwd)"
LOG="$PROJECT_ROOT/.log"

# Check if already running
if pgrep -f "$APP" > /dev/null; then
   echo "Adapter server is already running."
   echo "Stop it first with: ./scripts/stop.sh"
   exit 1
fi

# Activate venv and run server
source ".venv/bin/activate"
# Run in background with logging
PYTHONPATH=src python -m uvicorn $APP --host 0.0.0.0 --port $PORT > $LOG 2>&1 &

# Give the server a moment to start
sleep 3

# Check if the server is responding
if curl -s "http://localhost:$PORT/health" > /dev/null || curl -s "http://localhost:$PORT/docs" > /dev/null; then
    echo "✓ Server started successfully and is responding."
else
    echo "✗ Server started but may not be responding properly."
    echo "Check logs: tail -f $LOG"
fi

echo "Adapter server started in background."
echo "Check logs: tail -f $LOG"
echo "Server running on: http://localhost:$PORT"
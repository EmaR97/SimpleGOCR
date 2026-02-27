#!/usr/bin/env bash

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/.."
# Load .env if it exists (more compact)
[ -f ".env" ] && { set -a; source ".env"; set +a; }

# Use env vars with defaults
APP="${APP:-deepseek_local.main:app}"

# Find and kill the process
PID=$(pgrep -f "$APP")

if [ -z "$PID" ]; then
   echo "No adapter server process found."
   exit 0
fi

echo "Stopping adapter server (PID: $PID)..."
kill "$PID"

# Wait for graceful shutdown
for i in {1..5}; do
   if ! pgrep -f "$APP" > /dev/null; then
       echo "Adapter server stopped successfully."
       exit 0
   fi
   sleep 1
done

# Force kill if needed
if pgrep -f "$APP" > /dev/null; then
   echo "Force stopping..."
   pkill -9 -f "$APP"
   echo "Adapter server force stopped."
fi
#!/usr/bin/env bash
set -e

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "🔄 Restarting DeepSeek adapter server..."

# Stop the server first
echo "⏹️  Stopping server..."
"$SCRIPT_DIR/stop.sh"

# Give it a moment to fully shut down
sleep 2

# Start it again
echo "▶️  Starting server..."
"$SCRIPT_DIR/start.sh"

echo "✅ Restart complete!"
#!/bin/bash

# Kill all smart home processes

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
LOG_DIR="$PROJECT_DIR/logs"
mkdir -p "$LOG_DIR"
KILL_LOG="$LOG_DIR/kill.log"

echo "[$(date)] Starting kill script" >> "$KILL_LOG"

# Kill Flask server on port 5001
echo "[$(date)] Killing Flask server on port 5001..." >> "$KILL_LOG"
fuser -k 5001/tcp 2>/dev/null || true

# Kill app.py process
echo "[$(date)] Killing app.py..." >> "$KILL_LOG"
pkill -f "$PROJECT_DIR/.*/app.py" || true
pkill -f "$PROJECT_DIR/app.py" || true

# Kill smarthomevision.py process
echo "[$(date)] Killing smarthomevision.py..." >> "$KILL_LOG"
pkill -f "$PROJECT_DIR/.*/smarthomevision.py" || true
pkill -f "$PROJECT_DIR/smarthomevision.py" || true

# Kill any other Python processes from the smarthomevision directory
echo "[$(date)] Killing any remaining Python processes from $PROJECT_DIR..." >> "$KILL_LOG"
pkill -f "$PROJECT_DIR" || true

# Verify processes are gone
sleep 1
if pgrep -f "app.py" > /dev/null; then
    echo "[$(date)] WARNING: app.py still running, forcing kill..." >> "$KILL_LOG"
    pkill -9 -f "app.py"
fi

if pgrep -f "smarthomevision.py" > /dev/null; then
    echo "[$(date)] WARNING: smarthomevision.py still running, forcing kill..." >> "$KILL_LOG"
    pkill -9 -f "smarthomevision.py"
fi

echo "[$(date)] Kill script completed" >> "$KILL_LOG"
echo "All smart home processes killed"

#!/bin/bash

# Set up logging for the launch script only
LOG_DIR="/home/smarthomevision/SmartHomeVisionProduct/logs"
mkdir -p "$LOG_DIR"
BOOT_LOG="$LOG_DIR/boot.log"

# Wait for network to be ready after reboot
sleep 15

# Kill any existing Flask processes on port 5001
fuser -k 5001/tcp 2>/dev/null || true
sleep 2

# Navigate to your project directory
cd /home/smarthomevision/SmartHomeVisionProduct

# Activate the virtual environment
source /home/smarthomevision/SmartHomeVisionProduct/.venv/bin/activate

# Run the python scripts
# The '&' at the end runs the process in the background so the script continues
python ./app.py >> "$LOG_DIR/flask.log" 2>&1 &
FLASK_PID=$!
echo "[$(date)] Flask started with PID $FLASK_PID" >> "$BOOT_LOG"
sleep 2

python ./smarthomevision.py >> "$LOG_DIR/ai.log" 2>&1 &
AI_PID=$!
echo "[$(date)] AI started with PID $AI_PID" >> "$BOOT_LOG"

echo "[$(date)] Launch script completed" >> "$BOOT_LOG"
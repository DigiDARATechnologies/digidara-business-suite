#!/usr/bin/env bash
# Digidara Backend Restart Script for bash/WSL/Git Bash

PORT=8000
echo "[restart] Checking for processes listening on port $PORT..."

PID=$(lsof -ti :$PORT 2>/dev/null)
if [ -n "$PID" ]; then
    echo "[restart] Terminating existing process PID $PID on port $PORT..."
    kill -9 $PID 2>/dev/null || true
    sleep 0.5
fi

# Fallback for Windows Git Bash netstat
if command -v netstat >/dev/null 2>&1; then
    WIN_PIDS=$(netstat -ano | grep ":$PORT " | grep "LISTENING" | awk '{print $NF}' | sort -u)
    for wpid in $WIN_PIDS; do
        if [ "$wpid" -gt 0 ] 2>/dev/null; then
            echo "[restart] Terminating Windows process PID $wpid on port $PORT..."
            taskkill //F //PID $wpid 2>/dev/null || true
        fi
    done
fi

echo "[restart] Starting backend..."
if [ -f "./venv/Scripts/python.exe" ]; then
    ./venv/Scripts/python.exe main.py
elif [ -f "./venv/bin/python" ]; then
    ./venv/bin/python main.py
else
    python main.py
fi
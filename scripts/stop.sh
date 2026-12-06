#!/usr/bin/env bash
# EchoMind AI Stop Script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
PID_FILE="$DIR/data/server.pid"
MENU_PID_FILE="$DIR/data/menubar.pid"

echo "=== Stopping EchoMind AI ==="

if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if kill -0 "$PID" 2>/dev/null; then
        echo "Stopping server PID $PID..."
        kill "$PID" 2>/dev/null || true
    fi
    rm -f "$PID_FILE"
fi

if [ -f "$MENU_PID_FILE" ]; then
    MPID=$(cat "$MENU_PID_FILE")
    if kill -0 "$MPID" 2>/dev/null; then
        echo "Stopping menubar PID $MPID..."
        kill "$MPID" 2>/dev/null || true
    fi
    rm -f "$MENU_PID_FILE"
fi

echo "EchoMind AI has been stopped."

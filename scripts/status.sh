#!/usr/bin/env bash
# EchoMind AI Status Script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
PID_FILE="$DIR/data/server.pid"

echo "=== EchoMind AI Status ==="
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    PID=$(cat "$PID_FILE")
    echo "Status: RUNNING (PID: $PID)"
    echo "Dashboard URL: http://127.0.0.1:8765"
    ps -p "$PID" -o %cpu,%mem,rss,time,command
else
    echo "Status: STOPPED"
fi

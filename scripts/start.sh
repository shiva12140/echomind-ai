#!/usr/bin/env bash
# EchoMind AI Start Script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
PID_FILE="$DIR/data/server.pid"
MENU_PID_FILE="$DIR/data/menubar.pid"

mkdir -p "$DIR/data"

# Persist live Antigravity LS connection details when started inside Antigravity
if [ -n "$ANTIGRAVITY_LS_ADDRESS" ] && [ -n "$ANTIGRAVITY_CSRF_TOKEN" ]; then
    echo "{\"address\": \"$ANTIGRAVITY_LS_ADDRESS\", \"csrf_token\": \"$ANTIGRAVITY_CSRF_TOKEN\"}" > "$DIR/data/antigravity_env.json"
fi

# Start EchoMind Python server
if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    echo "EchoMind AI server is already running with PID $(cat "$PID_FILE")."
else
    echo "Starting EchoMind AI server on http://127.0.0.1:8765..."
    nohup python3 -u "$DIR/main.py" > "$DIR/data/server.log" 2>&1 &
    echo $! > "$PID_FILE"
    sleep 1
    if kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
        echo "Server started (PID: $(cat "$PID_FILE"))."
    else
        echo "Error: Server failed to start. Check $DIR/data/server.log"
        exit 1
    fi
fi

# Start native macOS Menu Bar app if compiled
if [ -f "$MENU_PID_FILE" ] && kill -0 "$(cat "$MENU_PID_FILE")" 2>/dev/null; then
    echo "EchoMind Menu Bar is already running."
else
    if [ -x "$DIR/app/ui/menubar/EchoMindMenu" ]; then
        echo "Starting macOS Menu Bar icon..."
        nohup "$DIR/app/ui/menubar/EchoMindMenu" > /dev/null 2>&1 &
        echo $! > "$MENU_PID_FILE"
        echo "Menu bar running (PID: $(cat "$MENU_PID_FILE"))."
    fi
fi

echo "✨ EchoMind AI is live!"
echo "👉 Open Dashboard: http://127.0.0.1:8765"

if [ "$1" = "--keep-awake" ] || [ "$1" = "-k" ]; then
    echo "☕ Caffeinate active: Mac will stay awake while running."
    nohup caffeinate -s -w "$(cat "$PID_FILE")" > /dev/null 2>&1 &
fi

#!/usr/bin/env bash
# EchoMind AI Uninstall Script
DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"

echo "=== Uninstalling EchoMind AI ==="
"$DIR/scripts/stop.sh" || true

echo "Removing EchoMind local application data..."
rm -rf "$HOME/Library/Application Support/EchoMindAI"

echo "Do you also want to remove the source directory at $DIR? (y/n)"
read -r CONFIRM
if [ "$CONFIRM" = "y" ] || [ "$CONFIRM" = "Y" ]; then
    echo "Removing $DIR..."
    rm -rf "$DIR"
    echo "EchoMind AI completely removed."
else
    echo "Source code preserved at $DIR. Local data cleared."
fi

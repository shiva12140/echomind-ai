#!/usr/bin/env bash
# EchoMind AI Installation Script
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
echo "=== Installing EchoMind AI ==="
echo "Project Directory: $DIR"

# 1. Compile native macOS Menu Bar app (Apple Silicon & Intel compatible)
if command -v swiftc >/dev/null 2>&1; then
    echo "Compiling native macOS Menu Bar item..."
    cd "$DIR/app/ui/menubar"
    swiftc -O -framework Cocoa -framework Carbon EchoMindMenu.swift -o EchoMindMenu
    chmod +x EchoMindMenu
    cd "$DIR"
else
    echo "Notice: 'swiftc' not found. Menu Bar app skipped (Web Dashboard works 100% without it)."
    echo "To enable Menu Bar icon later, run: xcode-select --install && ./scripts/install.sh"
fi

# 2. Make scripts executable
chmod +x "$DIR/main.py"
chmod +x "$DIR/scripts/"*.sh

# 3. Initialize clean SQLite DB
echo "Initializing local database..."
python3 -c "import sys; sys.path.insert(0, '$DIR'); from app.core.database import init_db; init_db(); print('Database schema initialized cleanly.')"

echo "=== Installation Complete! ==="
echo "To start EchoMind AI (inside Google Antigravity terminal): ./scripts/start.sh --keep-awake"

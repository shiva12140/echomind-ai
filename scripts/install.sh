#!/usr/bin/env bash
# EchoMind AI Installation Script
set -e

DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )/.." >/dev/null 2>&1 && pwd )"
echo "=== Installing EchoMind AI ==="
echo "Project Directory: $DIR"

# 0. Clear macOS Gatekeeper quarantine attributes if downloaded as a GitHub ZIP
if command -v xattr >/dev/null 2>&1; then
    xattr -dr com.apple.quarantine "$DIR" 2>/dev/null || true
fi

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

# 4. Check macOS Privacy / Full Disk Access for WhatsApp Desktop DB
python3 - << EOF
import sys
sys.path.insert(0, "$DIR")
from app.core.whatsapp_watcher import whatsapp_watcher
diag = whatsapp_watcher.diagnose_access()
if diag.get("available"):
    print("[WhatsApp] Read-only Desktop DB access verified.")
elif diag.get("reason") == "permission_denied":
    print("\n[ACTION NEEDED] macOS Privacy blocked reading WhatsApp Desktop DB:")
    print("  1. Open System Settings -> Privacy & Security -> Full Disk Access")
    print("  2. Turn ON toggle for Google Antigravity (and Terminal if using Terminal)")
    print("  3. Quick shortcut: open \"x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles\"")
    print("  Note: Import Chats (.zip/.txt) and Quick Reply work even without this permission.\n")
else:
    print(f"[WhatsApp] {diag.get('message')}")
EOF

echo "=== Installation Complete! ==="
echo "To start EchoMind AI (inside Google Antigravity terminal): ./scripts/start.sh --keep-awake"

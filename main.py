#!/usr/bin/env python3
"""
EchoMind AI — Entrypoint
Initializes clean local database, launches passive WhatsApp watcher, and runs web dashboard.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.core.database import init_db
from app.core.whatsapp_watcher import whatsapp_watcher
from app.ui.server import run_server


def main():
    print("=" * 60)
    print("✨ EchoMind AI — Personal Messaging Intelligence Copilot")
    print("✨ Antigravity Cloud Native • 0 MB Local Model • Zero Auto-Send")
    print("=" * 60)

    # 1. Initialize clean SQLite schema
    init_db()

    # 2. Start Passive WhatsApp Local Database Watcher (Zero Ban Risk)
    whatsapp_watcher.start()

    # 3. Launch Web Dashboard
    run_server()


if __name__ == "__main__":
    main()

# Antigravity Agent Setup Instructions for EchoMind AI

If the user asks you to install, configure, or start **EchoMind AI** on this Mac, run these steps:

1. Ensure dependencies & database are initialized:
   ```bash
   ./scripts/install.sh
   ```
2. Run the automated verification test suite (uses an isolated temporary DB):
   ```bash
   python3 tests/run_tests.py
   ```
3. Start the server (keeping live `$ANTIGRAVITY_LS_ADDRESS` and `$ANTIGRAVITY_CSRF_TOKEN` connected):
   ```bash
   ./scripts/stop.sh || true
   ./scripts/start.sh --keep-awake
   ```
4. Verify the server health endpoint returns `"antigravity_connected": true`:
   ```bash
   curl -s http://127.0.0.1:8765/api/status
   ```
5. Share the dashboard URL `http://127.0.0.1:8765` with the user and guide them to:
   - Confirm their name & chat export aliases in **Contacts & Setup**
   - Add their girlfriend / friends (selecting from WhatsApp Desktop chats if available)
   - Upload their WhatsApp (`.zip`/`.txt`) or Instagram (`.json`/`.html`) exports in **Import Chats** so Antigravity calibrates their exact personal texting style.

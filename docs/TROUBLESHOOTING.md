# EchoMind AI — Troubleshooting Guide

### 1. Dashboard says "AI Engine: Offline Fallback"
EchoMind uses your running Antigravity Cloud connection via `ANTIGRAVITY_LS_ADDRESS` and `ANTIGRAVITY_CSRF_TOKEN`.
If you restarted your Mac or Antigravity:
1. Open this folder in **Google Antigravity**.
2. Ask Antigravity (or run in Antigravity's built-in terminal):
   ```bash
   ./scripts/stop.sh && ./scripts/start.sh --keep-awake
   ```
3. Refresh `http://127.0.0.1:8765` — the AI Engine pill will turn green (`Antigravity Live`).

### 2. Import shows "0 messages matched your name"
Your WhatsApp or Instagram export may display your full name or nickname instead of your short name.
Check the **Senders found in export** message printed below the import button, enter your exact sender name in **Your Name in This Chat Export**, and import again (duplicates are automatically skipped, or you can Forget & re-import).

### 3. macOS Privacy / Full Disk Access / "Integrity" or "Cannot Read WhatsApp Chats"
macOS protects WhatsApp Desktop's `~/Library/Group Containers/group.net.whatsapp.WhatsApp.shared/ChatStorage.sqlite` folder via Privacy & Security (TCC) and quarantines `.zip` downloads from browsers:
1. **Grant Full Disk Access (for live WhatsApp reading):**
   - Open **System Settings → Privacy & Security → Full Disk Access** (quick command: `open "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles"`).
   - Enable **Google Antigravity** (and **Terminal** / **iTerm** if running commands there).
   - Also allow if macOS asks `"would like to access data from other apps"`.
   - Restart EchoMind: `./scripts/stop.sh && ./scripts/start.sh --keep-awake`.
2. **Downloaded as a GitHub ZIP ("integrity cannot be verified" / Gatekeeper):**
   ```bash
   xattr -dr com.apple.quarantine .
   ./scripts/install.sh
   ```
3. **Instant Workaround (No Permissions Needed):**
   - Export your chat directly from WhatsApp (`Export Chat → Without Media`) and upload the `.zip` / `.txt` under **Import Chats** — style calibration + **Quick Reply** (`⌥ Shift Space`) work immediately without reading WhatsApp's live container DB.
4. **Windows / Linux Users:** Live `ChatStorage.sqlite` watching works on **macOS WhatsApp Desktop** only; use **Import Chats** (`.zip` / `.txt` / `.json`) on other OSes.
5. Check that your contact's **Display Name** matches their WhatsApp Desktop chat title (use the **Quick-Pick from WhatsApp Desktop** dropdown once Full Disk Access is granted).

### 4. Port 8765 Already in Use
```bash
lsof -i :8765
kill -9 <PID>
./scripts/start.sh --keep-awake
```

### 5. Resetting Local Database Completely
```bash
./scripts/stop.sh
rm -f "$HOME/Library/Application Support/EchoMindAI/echomind.db"
./scripts/install.sh
```

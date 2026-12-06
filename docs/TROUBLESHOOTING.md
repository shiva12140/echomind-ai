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

### 3. WhatsApp Desktop not auto-triggering
- Verify macOS Privacy permissions: if macOS asks for **Full Disk Access** or folder access for Terminal/Python/Antigravity to read WhatsApp's `Group Containers` folder, allow it in **System Settings → Privacy & Security**.
- Check that your contact's **Display Name** matches their WhatsApp Desktop chat title (use the **Quick-Pick from WhatsApp Desktop** dropdown when adding the contact).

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

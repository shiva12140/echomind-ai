# ✨ EchoMind AI — Personal Messaging Copilot for macOS

> **Privacy-First • Antigravity Cloud AI • Zero Local LLM • Zero WhatsApp Ban Risk • Zero Auto-Send**

EchoMind AI is a lightweight personal messaging assistant for macOS. It learns **your exact texting style** from your own exported chats, watches WhatsApp Desktop passively in **read-only mode** for your allowlisted contacts (girlfriend, best friends, family), drafts replies in your authentic voice, copies them to your clipboard, and notifies you—while keeping you **100% in manual control** (`⌘V` + `Enter`).

---

## 🚀 Quick Setup (5 Minutes)

### Step 1: Prerequisites on Your Mac
1. **Google Antigravity** installed & signed in (provides cloud Gemini intelligence with zero local models).
2. **WhatsApp Desktop for Mac** installed & logged in (optional, needed for live passive auto-drafting; Quick Reply & Instagram work even without it).
3. **Python 3** (standard on macOS; run `python3 --version` to confirm).

### Step 2: Install & Launch via Antigravity
1. Unzip this folder anywhere on your Mac (for example `~/EchoMindAI`).
2. Open **Google Antigravity**, open this folder as your workspace, and send this message to Antigravity:
   > *"Read AGENT_SETUP.md and run install + start EchoMind AI for me."*
3. Antigravity will run:
   - `./scripts/install.sh` (compiles your native `✨ EchoMind` Menu Bar icon and initializes your private local SQLite DB)
   - `./scripts/start.sh --keep-awake` (starts the background watcher & dashboard on `http://127.0.0.1:8765`, and automatically connects Antigravity Cloud AI)

### Step 3: Personalize in Dashboard (`http://127.0.0.1:8765`)
1. Open **http://127.0.0.1:8765** in your browser.
2. Go to **Contacts & Setup**:
   - Confirm your name and your display name in WhatsApp/Instagram chat exports.
   - Add your **Girlfriend** and **Friends** to the allowlist (if WhatsApp Desktop is installed on your Mac, pick their exact chat names from the dropdown!).
   - Click **🧠 Memories** on a contact card to add real ground-truth context (for example: city/long-distance status, pet names you use, or topics to avoid).
3. Go to **Import Chats**:
   - Upload your WhatsApp chat export (`.zip` or `_chat.txt`) or Instagram export (`.json` / `.html`).
   - EchoMind learns your vocabulary, Hinglish spellings, bubble cadence, and emoji habits automatically using Antigravity Cloud AI.

---

## ⚡ How Daily Auto-Drafting Works

- **WhatsApp Desktop (Fully Automatic Passive Watcher):**
  - Reads macOS `ChatStorage.sqlite` in **read-only (`?mode=ro`)** mode — zero unofficial APIs, zero Meta network requests, zero ban risk.
  - Multi-message bursts are gathered for ~2 seconds and disentangled into short, separate bubbles.
  - Drafts are saved to **Draft Inbox**, copied to your clipboard (`pbcopy`), and announced via macOS Notification.
  - You switch to WhatsApp, hit **`⌘V`** to review, and press **`Enter`** yourself.

- **Instagram DMs (Zero-Risk Semi-Automatic):**
  - Import your Instagram `message_1.json` / `.html` export so EchoMind learns how you talk to that person on IG.
  - Copy any incoming DM, open the `✨ EchoMind` menu bar (`⌥ Shift Space`) or Dashboard, paste, and get your draft straight onto your clipboard.

---

## 🛡️ Built-In Safety Guarantees

- **Zero Auto-Send:** Capability-level block prevents pressing Enter or sending any message automatically.
- **Zero Local LLMs:** No Ollama, no PyTorch, no local model weights (~25 MB RAM idle).
- **100% Allowlist Only:** Only contacts you explicitly add and enable are ever monitored or analyzed.
- **Instant Forget:** Click **🗑 Forget** on any contact to permanently delete all locally stored messages, style profiles, memories, and drafts for that person.

---

## 🛠️ Management Commands

- **Install:** `./scripts/install.sh`
- **Start (Recommended via Antigravity):** `./scripts/start.sh --keep-awake`
- **Status:** `./scripts/status.sh`
- **Stop:** `./scripts/stop.sh`
- **Run Tests:** `python3 tests/run_tests.py`

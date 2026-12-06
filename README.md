# ✨ EchoMind AI — Personal Messaging Copilot for macOS

> **Privacy-First • Google Antigravity Cloud AI • Zero Local LLM • Zero WhatsApp Ban Risk • Zero Auto-Send**

EchoMind AI is an ultra-lightweight (~25 MB RAM) macOS personal messaging intelligence copilot. It learns **your authentic texting voice** from your own exported WhatsApp or Instagram chat archives, watches WhatsApp Desktop passively in **read-only mode** for allowlisted contacts only, drafts context-aware replies in your natural style, stages them on your macOS clipboard (`pbcopy`), and alerts you via native notification—keeping **you 100% in manual send control** (`⌘V` + `Enter`).

---

## ✨ Features

- **Zero Local AI Models:** Uses Google Antigravity's Cloud AI (`ConversationService` / Gemini Flash) with **0 MB local LLM weights**, zero GPU heat, and near-zero battery drain.
- **Zero-Ban Passive WhatsApp Watcher:** Reads macOS WhatsApp Desktop's local SQLite (`ChatStorage.sqlite`) strictly in read-only (`?mode=ro`) mode—no scraping, no unofficial WhatsApp APIs, no Meta requests.
- **Multi-Message Disentanglement:** Debounces message bursts (~2s) and addresses distinct questions across short, natural chat bubbles instead of robotic paragraphs.
- **Self-Service Contact Allowlist & Memories:** Add/pause/delete contacts directly in the Web UI (`http://127.0.0.1:8765`), pick WhatsApp chats from a live local list, and attach ground-truth relationship facts (`🧠 Memories`) so the AI never hallucinates.
- **One-Click Chat Archive Importer & AI Style DNA:** Drag-and-drop WhatsApp (`.zip` / `.txt`) or Instagram (`.json` / `.html`) exports with automatic Meta UTF-8 emoji decoding and AI persona calibration.
- **Dynamic Native macOS Menu Bar App (`EchoMindMenu.swift`):** Instant quick-reply prompt (`⌥ Shift Space`) dynamically synced with your allowlist.
- **Strict Capability-Level Safety:** Hard-blocks autonomous send / Enter keypresses; one-click **🚨 Emergency Stop** and full **🗑 Forget Contact** data wipe.

---

## 🚀 Quick Start (macOS)

### Prerequisites
- macOS (Apple Silicon or Intel) with Python 3
- **Google Antigravity** installed & signed in
- **WhatsApp Desktop for Mac** (optional; required for live background auto-drafting)

### Install & Run
Open this repository inside **Google Antigravity**, then ask Antigravity (or run in Antigravity's terminal):

```bash
./scripts/install.sh
./scripts/start.sh --keep-awake
```

Open **http://127.0.0.1:8765** in your browser:
1. Go to **Contacts & Setup**, set your name & chat export aliases, and add your approved contacts.
2. Go to **Import Chats**, upload a WhatsApp (`.zip` / `.txt`) or Instagram (`.json` / `.html`) export so EchoMind learns your exact texting DNA.

For detailed instructions, see [docs/README.md](docs/README.md) and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

---

## 🧪 Tests

```bash
python3 -B tests/run_tests.py
```

Tests run against an isolated temporary SQLite database and never modify your live local data.

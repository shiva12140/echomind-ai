<div align="center">

# ✨ EchoMind AI

**Privacy-First Personal Messaging Intelligence Copilot for macOS**

*Powered by Google Antigravity Cloud AI • Zero Local LLMs • Zero WhatsApp Ban Risk • Zero Auto-Send*

[![Platform](https://img.shields.io/badge/platform-macOS%20(Apple%20Silicon%20%7C%20Intel)-black?logo=apple)](https://github.com/shiva12140/echomind-ai)
[![Python](https://img.shields.io/badge/python-3.9%2B%20(Stdlib%20Only)-blue?logo=python)](https://github.com/shiva12140/echomind-ai)
[![AI Engine](https://img.shields.io/badge/AI-Google%20Antigravity%20Cloud-6366f1)](https://github.com/shiva12140/echomind-ai)
[![Safety](https://img.shields.io/badge/Auto--Send-Strictly%20Disabled-10b981)](https://github.com/shiva12140/echomind-ai)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

</div>

---

## 🧠 Why EchoMind AI?

Most AI messaging bots run heavy local LLMs (draining battery and RAM), sound painfully robotic, or automate clicking Send—putting personal WhatsApp/Instagram accounts at ban risk.

**EchoMind AI** takes a completely different approach:
- **0 MB Local Model Weights:** Delegates all intelligence to **Google Antigravity's Cloud AI** (`Gemini Flash`), keeping idle Mac footprint around **~25 MB RAM** with zero GPU heat.
- **Learns *Your* Real Texting DNA:** Analyzes your exported WhatsApp (`.zip` / `.txt`) and Instagram (`.json` / `.html`) conversations to mirror your exact vocabulary, Hinglish/English spellings, emoji frequency, bubble rhythm, and relationship dynamic.
- **Zero-Ban Passive WhatsApp Watcher:** Reads macOS WhatsApp Desktop's local `ChatStorage.sqlite` strictly in **read-only (`?mode=ro`)** mode for **allowlisted contacts only**—zero Meta API requests, zero scraping, zero browser automation.
- **100% Human-in-the-Loop (1-by-1 Bubble Queue):** Multi-line drafts copy **one bubble at a time** onto your macOS clipboard (`1/N` → `2/N` → `3/N`) and auto-advance within ~40ms after you hit `⌘V` + `Enter` (with a global `⌥N` hotkey backup) so replies send like natural real texts.

---

## 🏗️ Architecture

```mermaid
flowchart LR
    WA["WhatsApp Desktop on macOS<br/>ChatStorage.sqlite read-only"] -->|Allowlist Watch| W["Burst Debouncer & Context Puller"]
    EXP["Chat Archives<br/>.zip / .txt / .json / .html"] -->|Importer & UTF-8 Fix| DB["Local SQLite + FTS5<br/>echomind.db"]
    W --> RG["Reply Generator<br/>Persona & Anti-Cringe Engine"]
    DB -->|Memories & Style DNA| RG
    RG <-->|Connect HTTP+JSON| AG["Google Antigravity Cloud AI<br/>Gemini Flash"]
    RG --> SAFE["FailSafe Controller<br/>Zero Auto-Send"]
    SAFE -->|pbcopy & Notification| CLIP["macOS Clipboard<br/>Manual Paste & Enter"]
    SAFE --> UI["Web Dashboard & Menu Bar"]
```

---

## ✨ Key Features

| Capability | Details |
| :--- | :--- |
| **Passive WhatsApp Auto-Drafting** | Watches `ChatStorage.sqlite` in read-only mode, debounces multi-message bursts (2s), pulls live chat context, and stages drafts straight onto your clipboard. |
| **Instagram DM Support** | Imports Instagram `.json` / `.html` exports (fixing Meta UTF-8 mojibake) for persona learning + instant Quick Reply via Dashboard or `⌥ Shift Space` Menu Bar shortcut. |
| **Multi-Topic Disentanglement** | Splits responses into short, natural bubbles addressing distinct questions separately rather than generating generic walls of text. |
| **Self-Service Onboarding UI** | Set your name/chat aliases, pick WhatsApp Desktop chats directly from a dropdown, calibrate AI Style DNA, pause/resume contacts, or edit relationship facts (`🧠 Memories`). |
| **1-by-1 Sequential Bubble Queue** | Stages multi-line replies one bubble at a time (`1/N`) and auto-loads the next bubble on clipboard right after each WhatsApp `Enter` send (`40ms` WAL detection + `⌥N` global hotkey + `✨ 1/N` Menu Bar badge). |
| **Native macOS Menu Bar App** | Lightweight compiled Swift Cocoa/Carbon binary (`EchoMindMenu`) dynamically populated with your allowlisted contacts and live bubble queue counter. |
| **Hard Capability Guardrails** | `FailSafeController` blocks any autonomous send/Return action at code level, includes one-click **🚨 Emergency Stop**, and **🗑 Forget Contact** permanently wipes all local data for a person. |

---

## 🚀 Quick Start (macOS)

### Prerequisites
- **macOS** (Apple Silicon or Intel) with Python 3.9+
- **Google Antigravity** installed and signed in
- **WhatsApp Desktop for Mac** *(optional—only needed for live passive auto-drafting)*

### 1. Clone the Repository
```bash
git clone https://github.com/shiva12140/echomind-ai.git
cd echomind-ai
```

### 2. Install & Launch via Antigravity
Open the `echomind-ai` folder inside **Google Antigravity** and run (or ask Antigravity to follow [`AGENT_SETUP.md`](AGENT_SETUP.md)):

```bash
./scripts/install.sh
./scripts/start.sh --keep-awake
```

### 3. Configure in the Dashboard
Open **http://127.0.0.1:8765** in your browser:
1. Open **Contacts & Setup** → set your name & chat export aliases → add your approved contacts (or pick from WhatsApp Desktop chats).
2. Add ground-truth relationship context under **🧠 Memories** (e.g., long-distance city, boundaries, nicknames).
3. Open **Import Chats** → upload a WhatsApp (`.zip` / `.txt`) or Instagram (`.json` / `.html`) archive to calibrate your personal texting DNA.

---

## 📁 Project Structure

```text
echomind-ai/
├── main.py                      # Entrypoint (DB init, passive watcher, HTTP server)
├── AGENT_SETUP.md               # 1-prompt Antigravity setup instructions
├── app/
│   ├── core/
│   │   ├── config.py            # Portable paths & security flags
│   │   ├── database.py          # SQLite schema, FTS5 search & cascade wipe
│   │   ├── intelligence.py      # Antigravity Cloud Connect HTTP+JSON bridge
│   │   ├── importer.py          # WhatsApp TXT/ZIP & Instagram JSON/HTML parsers
│   │   ├── style_engine.py      # Empirical stats + AI Style DNA calibration
│   │   ├── memory.py            # Ground-truth memories, FTS5 & approved examples
│   │   ├── reply_generator.py   # Persona-grounded multi-bubble draft engine
│   │   ├── whatsapp_watcher.py  # Read-only WhatsApp Desktop burst watcher
│   │   ├── security.py          # Zero-auto-send enforcement & input sanitizer
│   │   └── reports.py           # Daily communication summaries
│   └── ui/
│       ├── server.py            # Threaded stdlib HTTP server & REST API (:8765)
│       ├── static/              # Dark/Light Web Dashboard (HTML/CSS/JS)
│       └── menubar/             # Native macOS Swift status bar app
├── scripts/                     # install.sh, start.sh, stop.sh, status.sh, uninstall.sh
├── docs/                        # Detailed setup & troubleshooting guides
└── tests/                       # Isolated temp-DB automated test suite
```

---

## 🛠️ Management & Testing

| Action | Command |
| :--- | :--- |
| **Start Copilot (+ Keep Mac Awake)** | `./scripts/start.sh --keep-awake` |
| **Check Status** | `./scripts/status.sh` |
| **Stop Server & Menu Bar** | `./scripts/stop.sh` |
| **Run Test Suite (Isolated DB)** | `python3 -B tests/run_tests.py` |
| **Uninstall Local Data** | `./scripts/uninstall.sh` |

For common fixes (Antigravity connection status, macOS permissions, attribution mismatch), check [docs/README.md](docs/README.md) and [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

---

## ⚠️ Privacy & Disclaimer

- Zero external Python dependencies (100% Python standard library + native macOS Cocoa).
- All personal chat archives, memories, and drafts remain locally in `~/Library/Application Support/EchoMindAI/echomind.db` (ignored by Git).
- Built strictly as a manual-send personal productivity copilot using official/read-only local interfaces.

## 📄 License

Distributed under the [MIT License](LICENSE).

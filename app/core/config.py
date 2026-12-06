"""
EchoMind AI Configuration
Central settings, portable directory paths, and runtime security flags.
"""
import os
import json
from pathlib import Path

# Portable Base Paths (works regardless of where the folder is extracted)
BASE_DIR = Path(__file__).resolve().parent.parent.parent
DATA_DIR = BASE_DIR / "data"
APP_SUPPORT_DIR = Path.home() / "Library" / "Application Support" / "EchoMindAI"

APP_SUPPORT_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)

# Database Path (supports ECHOMIND_DB_PATH override for isolated testing)
DB_PATH = Path(os.environ.get("ECHOMIND_DB_PATH", str(APP_SUPPORT_DIR / "echomind.db")))
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

# Server
SERVER_HOST = "127.0.0.1"
SERVER_PORT = int(os.environ.get("ECHOMIND_PORT", "8765"))


def _read_env_file() -> dict:
    env_file = DATA_DIR / "antigravity_env.json"
    if env_file.exists():
        try:
            with open(env_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
    return {}


def get_antigravity_ls_address() -> str:
    """Returns Antigravity Language Server address from env or persisted startup state."""
    return os.environ.get("ANTIGRAVITY_LS_ADDRESS", "") or _read_env_file().get("address", "")


def get_antigravity_csrf_token() -> str:
    """Returns Antigravity CSRF token from env or persisted startup state."""
    return os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "") or _read_env_file().get("csrf_token", "")


# Security Policy (Immutable Defaults)
ZERO_AUTONOMOUS_SEND = True
ALLOW_UNOFFICIAL_APIS = False
STRICT_LOCAL_PROCESSING = True

# Clean Default Owner Settings (Personalized via UI Onboarding)
DEFAULT_OWNER_SETTINGS = {
    "owner_name": "Me",
    "sender_match_hint": "Me",
    "global_style_notes": ""
}

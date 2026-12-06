"""
EchoMind AI Passive WhatsApp Desktop Watcher (macOS Read-Only)
Zero Ban Risk • Live DB Context • Multi-Contact Threaded Burst Disentanglement
"""
import re
import sqlite3
import time
import threading
import subprocess
import logging
from pathlib import Path
from typing import Dict, Any, List

from app.core.database import list_contacts, get_user_settings, get_contact_by_id
from app.core.reply_generator import ReplyGenerator
from app.core.security import security_controller

logger = logging.getLogger("echomind.watcher")

WHATSAPP_DB_PATH = (
    Path.home()
    / "Library"
    / "Group Containers"
    / "group.net.whatsapp.WhatsApp.shared"
    / "ChatStorage.sqlite"
)


class WhatsAppLocalWatcher:
    def __init__(self, check_interval_seconds: float = 1.2, debounce_seconds: float = 2.0):
        self.interval = check_interval_seconds
        self.debounce_seconds = debounce_seconds
        self._running = False
        self._thread: threading.Thread = None
        self._last_seen_pk = 0
        self._monitored_sessions: Dict[int, int] = {}  # session_pk -> contact_id
        self._pending_bursts: Dict[int, Dict[str, Any]] = {}
        self._burst_timers: Dict[int, float] = {}

    def is_available(self) -> bool:
        return WHATSAPP_DB_PATH.exists()

    def get_read_only_connection(self) -> sqlite3.Connection:
        """Opens macOS WhatsApp SQLite database strictly in read-only mode."""
        conn = sqlite3.connect(f"file:{WHATSAPP_DB_PATH}?mode=ro", uri=True, timeout=2.5)
        conn.execute("PRAGMA busy_timeout = 2500")
        return conn

    def list_available_chats(self, limit: int = 60) -> List[Dict[str, Any]]:
        """
        Safely returns recent 1-on-1 WhatsApp partner names from local ChatStorage.sqlite
        so the user can select contacts accurately in the dashboard allowlist.
        """
        if not self.is_available():
            return []
        try:
            conn = self.get_read_only_connection()
            rows = conn.execute(
                """
                SELECT Z_PK, ZPARTNERNAME
                FROM ZWACHATSESSION
                WHERE ZSESSIONTYPE = 0 AND ZPARTNERNAME IS NOT NULL AND TRIM(ZPARTNERNAME) != ''
                ORDER BY ZLASTMESSAGEDATE DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
            conn.close()
            return [{"session_id": r[0], "partner_name": r[1]} for r in rows]
        except Exception as e:
            logger.error(f"Error listing WhatsApp chats: {e}")
            return []

    def get_live_chat_context(self, session_pk: int, contact_name: str, limit: int = 35) -> str:
        """Fetches recent live conversation lines cleanly labeled for owner vs contact."""
        if not self.is_available():
            return ""
        owner_name = get_user_settings().get("owner_name") or "Me"
        try:
            conn = self.get_read_only_connection()
            rows = conn.execute(
                """
                SELECT ZTEXT, ZISFROMME, ZMESSAGEDATE
                FROM ZWAMESSAGE
                WHERE ZCHATSESSION = ? AND ZTEXT IS NOT NULL
                ORDER BY Z_PK DESC LIMIT ?
                """,
                (session_pk, limit),
            ).fetchall()
            conn.close()

            formatted = []
            for r in reversed(rows):
                sender = owner_name if r[1] == 1 else contact_name
                text = r[0].strip()
                if text:
                    formatted.append(f"{sender}: {text}")
            return "\n".join(formatted)
        except Exception as e:
            logger.error(f"Error fetching live context: {e}")
            return ""

    def discover_monitored_sessions(self) -> Dict[int, int]:
        """Maps WhatsApp local session IDs dynamically to all enabled EchoMind contacts."""
        if not self.is_available():
            self._monitored_sessions = {}
            return {}

        conn = self.get_read_only_connection()
        cursor = conn.cursor()
        session_map: Dict[int, int] = {}

        try:
            contacts = list_contacts()
            for c in contacts:
                if not c.get("allow_analysis"):
                    continue
                if c.get("platform", "whatsapp").lower() not in ("whatsapp", "both"):
                    continue

                partner = (c.get("whatsapp_partner_name") or c["display_name"] or "").strip()
                if not partner:
                    continue

                # Priority 1: exact match on ZPARTNERNAME
                rows = cursor.execute(
                    "SELECT Z_PK FROM ZWACHATSESSION WHERE ZPARTNERNAME = ? AND ZSESSIONTYPE = 0",
                    (partner,),
                ).fetchall()

                # Priority 2: LIKE match on cleaned name or longest word token
                if not rows:
                    partner_clean = re.sub(r"[^\w\s]", "", partner).strip()
                    candidates = [partner, partner_clean] + sorted(
                        [t for t in partner_clean.split() if len(t) >= 3],
                        key=len,
                        reverse=True,
                    )
                    for term in candidates:
                        if not term:
                            continue
                        rows = cursor.execute(
                            "SELECT Z_PK FROM ZWACHATSESSION WHERE ZPARTNERNAME LIKE ? AND ZSESSIONTYPE = 0",
                            (f"%{term}%",),
                        ).fetchall()
                        if rows:
                            break

                for r in rows:
                    session_map[r[0]] = c["id"]

        except Exception as e:
            logger.error(f"Error mapping WhatsApp sessions: {e}")
        finally:
            conn.close()

        self._monitored_sessions = session_map
        return session_map

    def get_max_message_pk(self) -> int:
        if not self.is_available():
            return 0
        try:
            conn = self.get_read_only_connection()
            val = conn.execute("SELECT MAX(Z_PK) FROM ZWAMESSAGE").fetchone()[0]
            conn.close()
            return val or 0
        except Exception:
            return 0

    def start(self):
        if not self.is_available():
            print("[Watcher] WhatsApp Desktop database not found on this Mac. Live auto-watcher paused; Quick Reply & Import remain active.")
            return

        self.discover_monitored_sessions()
        self._last_seen_pk = self.get_max_message_pk()
        self._running = True
        self._thread = threading.Thread(target=self._watch_loop, daemon=True)
        self._thread.start()
        print(f"[Watcher] Passive WhatsApp Watcher active (Initial PK: {self._last_seen_pk})")
        print(f"[Watcher] Monitored sessions: {list(self._monitored_sessions.keys())}")

    def stop(self):
        self._running = False

    def _watch_loop(self):
        last_discovery_time = time.time()
        while self._running:
            time.sleep(self.interval)

            if not security_controller.is_operational:
                continue

            now = time.time()
            if now - last_discovery_time > 30:
                self.discover_monitored_sessions()
                last_discovery_time = now

            session_pks = tuple(self._monitored_sessions.keys())
            if not session_pks:
                continue

            # 1. Poll read-only for newly arrived messages from allowlisted contacts
            try:
                conn = self.get_read_only_connection()
                placeholders = ",".join("?" for _ in session_pks)
                query = f"""
                    SELECT Z_PK, ZCHATSESSION, ZTEXT
                    FROM ZWAMESSAGE
                    WHERE Z_PK > ?
                      AND ZISFROMME = 0
                      AND ZTEXT IS NOT NULL
                      AND ZCHATSESSION IN ({placeholders})
                    ORDER BY Z_PK ASC
                """
                params = (self._last_seen_pk,) + session_pks
                new_msgs = conn.execute(query, params).fetchall()
                conn.close()

                now = time.time()
                for msg_pk, session_id, text in new_msgs:
                    self._last_seen_pk = max(self._last_seen_pk, msg_pk)
                    contact_id = self._monitored_sessions.get(session_id)
                    if not contact_id:
                        continue

                    clean_text = text.strip()
                    if not clean_text:
                        continue

                    if contact_id not in self._pending_bursts:
                        self._pending_bursts[contact_id] = {"session_id": session_id, "messages": []}
                    self._pending_bursts[contact_id]["messages"].append(clean_text)
                    self._pending_bursts[contact_id]["session_id"] = session_id
                    self._burst_timers[contact_id] = now
                    print(f"[Watcher] Queued message burst ({len(self._pending_bursts[contact_id]['messages'])} msg)...")

            except Exception:
                pass

            # 2. Dispatch settled bursts in background worker threads (never blocks loop)
            now = time.time()
            settled_contacts = [
                cid for cid, last_time in list(self._burst_timers.items())
                if now - last_time >= self.debounce_seconds
            ]

            for cid in settled_contacts:
                burst_data = self._pending_bursts.pop(cid, None)
                self._burst_timers.pop(cid, None)
                if burst_data and burst_data.get("messages"):
                    combined_text = "\n".join(burst_data["messages"])
                    session_id = burst_data["session_id"]
                    msg_count = len(burst_data["messages"])
                    threading.Thread(
                        target=self._handle_settled_burst,
                        args=(cid, session_id, combined_text, msg_count),
                        daemon=True,
                    ).start()

    def _handle_settled_burst(self, contact_id: int, session_id: int, incoming_text: str, message_count: int):
        contact = get_contact_by_id(contact_id)
        if not contact or not contact.get("allow_analysis"):
            return

        contact_name = contact["display_name"]
        tone = contact.get("tone", "natural")
        live_context = self.get_live_chat_context(session_id, contact_name=contact_name, limit=35)

        print(f"\n[Watcher] Burst settled from {contact_name} ({message_count} messages).")
        result = ReplyGenerator.generate_reply(
            contact_id=contact_id,
            incoming_message=incoming_text,
            tone_override=tone,
            live_context=live_context,
        )

        if result.get("success"):
            draft = result["recommended_draft"]
            print(f"[Watcher] Draft ready for {contact_name} (ID {result.get('draft_id')}).")

            security_controller.copy_to_clipboard(draft)

            first_line = draft.splitlines()[0] if draft else ""
            clean_first_line = first_line.replace('"', '\\"').replace("\\", "")
            notif_script = (
                f'display notification "Draft on clipboard: \'{clean_first_line[:45]}...\''
                f' — Switch to WhatsApp, press Cmd+V then Enter." '
                f'with title "EchoMind: {contact_name}" sound name "Glass"'
            )
            try:
                subprocess.run(["osascript", "-e", notif_script], capture_output=True)
            except Exception:
                pass


# Global watcher instance
whatsapp_watcher = WhatsAppLocalWatcher()

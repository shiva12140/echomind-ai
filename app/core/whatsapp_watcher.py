"""
EchoMind AI Passive WhatsApp Desktop Watcher (macOS Read-Only)
Zero Ban Risk • Live DB Context • Multi-Contact Threaded Burst Disentanglement
"""
import os
import sys
import re
import sqlite3
import time
import threading
import subprocess
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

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
WHATSAPP_CONTAINER_DIR = WHATSAPP_DB_PATH.parent


class WhatsAppLocalWatcher:
    def __init__(self, check_interval_seconds: float = 1.2, debounce_seconds: float = 2.0):
        self.interval = check_interval_seconds
        self.fast_interval = 0.04
        self.queue_ttl_seconds = 600.0
        self.debounce_seconds = debounce_seconds
        self._running = False
        self._thread: threading.Thread = None
        self._last_seen_pk = 0
        self._monitored_sessions: Dict[int, int] = {}  # session_pk -> contact_id
        self._pending_bursts: Dict[int, Dict[str, Any]] = {}
        self._burst_timers: Dict[int, float] = {}
        self._queue_lock = threading.RLock()
        self._active_queue: Optional[Dict[str, Any]] = None

    def _play_sound(self, sound_name: str):
        """Plays a subtle non-blocking macOS system sound."""
        sound_path = f"/System/Library/Sounds/{sound_name}.aiff"
        if os.path.exists(sound_path):
            try:
                subprocess.Popen(
                    ["afplay", sound_path],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except Exception:
                pass

    def get_session_max_pk(self, session_pk: int) -> int:
        if not self.is_available() or not session_pk:
            return self.get_max_message_pk()
        try:
            conn = self.get_read_only_connection()
            val = conn.execute(
                "SELECT COALESCE(MAX(Z_PK), 0) FROM ZWAMESSAGE WHERE ZCHATSESSION = ?",
                (session_pk,),
            ).fetchone()[0]
            conn.close()
            return val or 0
        except Exception:
            return 0

    def get_session_for_contact(self, contact_id: int) -> int:
        if not self._monitored_sessions:
            self.discover_monitored_sessions()
        for spk, cid in self._monitored_sessions.items():
            if cid == contact_id:
                return spk
        return 0

    def get_queue_status(self) -> Dict[str, Any]:
        with self._queue_lock:
            if not self._active_queue:
                return {"active": False}
            if (time.time() - self._active_queue["armed_at"]) > self.queue_ttl_seconds:
                self._active_queue = None
                return {"active": False}
            q = self._active_queue
            return {
                "active": True,
                "contact_id": q["contact_id"],
                "contact_name": q["contact_name"],
                "session_id": q["session_id"],
                "bubbles": list(q["bubbles"]),
                "index": q["index"],
                "total": len(q["bubbles"]),
                "current_bubble": q["bubbles"][q["index"]],
                "remaining": len(q["bubbles"]) - q["index"],
                "full_text": "\n".join(q["bubbles"]),
            }

    def arm_queue(self, session_id: int, contact_id: int, contact_name: str, draft_text: str) -> Dict[str, Any]:
        """Splits a multi-line reply into 1-by-1 bubbles and arms only bubble 1 on clipboard."""
        bubbles = [line.strip() for line in (draft_text or "").splitlines() if line.strip()]
        if not bubbles:
            return {"active": False}

        security_controller.copy_to_clipboard(bubbles[0])

        if len(bubbles) == 1:
            with self._queue_lock:
                self._active_queue = None
            return {
                "active": False,
                "single": True,
                "bubbles": bubbles,
                "current_bubble": bubbles[0],
                "total": 1,
            }

        resolved_session = session_id or self.get_session_for_contact(contact_id)
        baseline_pk = self.get_session_max_pk(resolved_session)
        with self._queue_lock:
            self._active_queue = {
                "session_id": resolved_session,
                "contact_id": contact_id,
                "contact_name": contact_name,
                "bubbles": bubbles,
                "index": 0,
                "last_sent_pk": baseline_pk,
                "armed_at": time.time(),
                "pending_manual_echo": None,
                "last_manual_at": 0.0,
            }
        print(f"[Watcher] Bubble Queue [1/{len(bubbles)}] staged: {bubbles[0]}")
        return self.get_queue_status()

    def advance_queue(self, source: str = "manual", sent_pk: int = 0, sent_text: str = "") -> Dict[str, Any]:
        """Advances clipboard to the next queued bubble after send or manual skip."""
        with self._queue_lock:
            if not self._active_queue:
                return {"active": False}
            q = self._active_queue

            # Prevent double-skip if user triggered manual next right before DB commit flushed
            if source == "db" and q.get("pending_manual_echo"):
                if (time.time() - q.get("last_manual_at", 0.0)) < 5.0 and sent_text.strip().lower() == q["pending_manual_echo"]:
                    q["pending_manual_echo"] = None
                    q["last_sent_pk"] = max(q["last_sent_pk"], sent_pk)
                    return self.get_queue_status()

            if source == "manual":
                q["pending_manual_echo"] = q["bubbles"][q["index"]].strip().lower()
                q["last_manual_at"] = time.time()
            else:
                q["last_sent_pk"] = max(q["last_sent_pk"], sent_pk)

            q["index"] += 1
            if q["index"] >= len(q["bubbles"]):
                total = len(q["bubbles"])
                cname = q["contact_name"]
                self._active_queue = None
                self._play_sound("Pop")
                print(f"[Watcher] All {total} bubbles sent for {cname}. Queue cleared.")
                return {"active": False, "completed": True}

            next_bubble = q["bubbles"][q["index"]]
            security_controller.copy_to_clipboard(next_bubble)
            q["armed_at"] = time.time()
            self._play_sound("Tink")
            print(f"[Watcher] Bubble Queue [{q['index'] + 1}/{len(q['bubbles'])}] staged: {next_bubble}")
            return self.get_queue_status()

    def clear_queue(self) -> Dict[str, Any]:
        with self._queue_lock:
            self._active_queue = None
        return {"active": False}

    def diagnose_access(self) -> Dict[str, Any]:
        """Checks whether macOS WhatsApp Desktop SQLite DB is present and readable."""
        if sys.platform != "darwin":
            return {
                "available": False,
                "reason": "unsupported_os",
                "message": "Live WhatsApp DB watcher requires macOS WhatsApp Desktop. Use Import Chats (.zip/.txt) for any OS.",
            }

        try:
            if WHATSAPP_CONTAINER_DIR.exists():
                os.listdir(WHATSAPP_CONTAINER_DIR)
        except PermissionError:
            return {
                "available": False,
                "reason": "permission_denied",
                "message": (
                    "macOS Privacy blocked access to WhatsApp Group Containers. "
                    "Enable Full Disk Access for Antigravity/Terminal in System Settings -> Privacy & Security -> Full Disk Access."
                ),
            }
        except OSError:
            pass

        if not WHATSAPP_DB_PATH.exists():
            return {
                "available": False,
                "reason": "not_found",
                "message": "WhatsApp Desktop Mac database (ChatStorage.sqlite) not found. Open WhatsApp Desktop or use Import Chats (.zip/.txt).",
            }

        try:
            conn = self.get_read_only_connection()
            conn.execute("SELECT 1 FROM ZWACHATSESSION LIMIT 1").fetchone()
            conn.close()
            return {"available": True, "reason": "ok", "message": "WhatsApp Desktop DB connected (read-only)."}
        except PermissionError:
            return {
                "available": False,
                "reason": "permission_denied",
                "message": (
                    "macOS Privacy blocked reading WhatsApp ChatStorage.sqlite. "
                    "Enable Full Disk Access for Antigravity/Terminal in System Settings -> Privacy & Security -> Full Disk Access."
                ),
            }
        except (sqlite3.OperationalError, OSError) as e:
            err = str(e).lower()
            if any(k in err for k in ("unable to open", "not permitted", "denied", "authorization", "permission")):
                return {
                    "available": False,
                    "reason": "permission_denied",
                    "message": (
                        "macOS Privacy blocked reading WhatsApp ChatStorage.sqlite. "
                        "Enable Full Disk Access for Antigravity/Terminal in System Settings -> Privacy & Security -> Full Disk Access."
                    ),
                }
            return {"available": False, "reason": "db_error", "message": f"WhatsApp DB access issue: {e}"}

    def is_available(self) -> bool:
        return bool(self.diagnose_access().get("available"))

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

                # Priority 2: normalized full name first, then specific non-honorific token >= 4 chars
                if not rows:
                    ignore_tokens = {"bro", "sis", "sir", "ji", "friend", "best"}
                    partner_clean = re.sub(r"[^\w\s]", "", partner).strip()
                    candidates = [partner_clean] + sorted(
                        [t for t in partner_clean.split() if len(t) >= 4 and t.lower() not in ignore_tokens],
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
        diag = self.diagnose_access()
        if not diag.get("available"):
            if diag.get("reason") == "permission_denied":
                print(
                    "[Watcher] 🔒 macOS Privacy blocked reading WhatsApp DB (ChatStorage.sqlite).\n"
                    "[Watcher] Fix: System Settings -> Privacy & Security -> Full Disk Access -> enable Antigravity/Terminal, then restart EchoMind.\n"
                    "[Watcher] Quick open: open \"x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles\""
                )
            else:
                print(f"[Watcher] {diag.get('message')} Live auto-watcher paused; Quick Reply & Import remain active.")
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
            with self._queue_lock:
                has_active_queue = self._active_queue is not None
            time.sleep(self.fast_interval if has_active_queue else self.interval)

            if not security_controller.is_operational:
                continue

            now = time.time()
            if now - last_discovery_time > 30:
                self.discover_monitored_sessions()
                last_discovery_time = now

            conn = None
            try:
                conn = self.get_read_only_connection()
                cursor = conn.cursor()

                # 1a. Fast outgoing-send detection when multi-bubble queue is active
                with self._queue_lock:
                    q_snapshot = dict(self._active_queue) if self._active_queue else None

                if q_snapshot and q_snapshot.get("session_id"):
                    if (now - q_snapshot["armed_at"]) > self.queue_ttl_seconds:
                        self.clear_queue()
                    else:
                        outgoing_rows = cursor.execute(
                            """
                            SELECT Z_PK, ZTEXT
                            FROM ZWAMESSAGE
                            WHERE Z_PK > ?
                              AND ZCHATSESSION = ?
                              AND ZISFROMME = 1
                              AND ZTEXT IS NOT NULL
                            ORDER BY Z_PK ASC
                            """,
                            (q_snapshot["last_sent_pk"], q_snapshot["session_id"]),
                        ).fetchall()
                        for out_pk, out_text in outgoing_rows:
                            self.advance_queue(source="db", sent_pk=out_pk, sent_text=out_text or "")

                # 1b. Poll read-only for newly arrived messages from allowlisted contacts
                session_pks = tuple(self._monitored_sessions.keys())
                if not session_pks:
                    continue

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
                new_msgs = cursor.execute(query, params).fetchall()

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
            finally:
                if conn is not None:
                    try:
                        conn.close()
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

            queue_info = self.arm_queue(session_id, contact_id, contact_name, draft)
            first_line = queue_info.get("current_bubble") or (draft.splitlines()[0] if draft else "")
            clean_first_line = first_line.replace("\\", "").replace('"', "'")
            clean_contact = contact_name.replace("\\", "").replace('"', "'")

            if queue_info.get("active"):
                total = queue_info["total"]
                notif_title = f"EchoMind: {clean_contact} (1/{total})"
                notif_body = f"1/{total} ready: '{clean_first_line[:42]}' — Press Cmd+V + Enter (auto-next)"
            else:
                notif_title = f"EchoMind: {clean_contact}"
                notif_body = f"Draft on clipboard: '{clean_first_line[:45]}' — Press Cmd+V then Enter."

            notif_script = f'display notification "{notif_body}" with title "{notif_title}" sound name "Glass"'
            try:
                subprocess.run(["osascript", "-e", notif_script], capture_output=True)
            except Exception:
                pass


# Global watcher instance
whatsapp_watcher = WhatsAppLocalWatcher()

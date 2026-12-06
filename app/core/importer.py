"""
EchoMind AI Multi-Platform Chat Importer
Supports WhatsApp TXT/ZIP exports, Instagram JSON/HTML exports, browser uploads (bytes),
and plain pasted text. Deduplicates messages and detects sender attribution dynamically.
"""
import io
import re
import json
import zipfile
import hashlib
from html.parser import HTMLParser
from typing import Dict, Any, List, Optional
from app.core.database import get_db_connection, get_user_settings


def _fix_meta_mojibake(text: str) -> str:
    """Fixes Meta JSON/HTML double-encoded UTF-8 strings (latin1 -> utf-8)."""
    if not text:
        return ""
    try:
        return text.encode("latin1").decode("utf-8")
    except Exception:
        return text


class _InstagramHTMLParser(HTMLParser):
    """Lightweight stdlib parser for Meta Instagram HTML message exports."""

    def __init__(self):
        super().__init__()
        self.messages: List[Dict[str, str]] = []
        self._in_block = False
        self._capture_role: Optional[str] = None
        self._current: Dict[str, str] = {}
        self._buf: List[str] = []

    def handle_starttag(self, tag, attrs):
        attr_map = dict(attrs)
        cls = attr_map.get("class", "")
        if tag == "div" and "pam" in cls:
            self._in_block = True
            self._current = {"sender": "", "text": "", "timestamp": ""}
        elif self._in_block:
            if tag == "div" and "_2ph_ _a6-h" in cls:
                self._capture_role = "sender"
                self._buf = []
            elif tag == "div" and "_2ph_ _a6-p" in cls:
                self._capture_role = "text"
                self._buf = []
            elif tag == "div" and "_3-94 _a6-o" in cls:
                self._capture_role = "timestamp"
                self._buf = []

    def handle_data(self, data):
        if self._capture_role:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if self._capture_role and tag == "div":
            val = _fix_meta_mojibake("".join(self._buf).strip())
            if self._capture_role == "text" and self._current["text"]:
                if val:
                    self._current["text"] += "\n" + val
            else:
                self._current[self._capture_role] = val
            self._capture_role = None
            if (
                self._current.get("sender")
                and self._current.get("text")
                and self._current.get("timestamp")
            ):
                self.messages.append(dict(self._current))
                self._current = {"sender": "", "text": "", "timestamp": ""}
                self._in_block = False


class ChatImporter:
    """Imports chat exports, detects sender attribution, and stores deduplicated messages."""

    # Matches WhatsApp iOS/macOS & Android formats:
    # [29/11/24, 02:43:00] Sender: Message OR 29/11/24, 02:43 pm - Sender: Message
    WHATSAPP_PATTERN = re.compile(
        r"^[\u200e\ufeff]?\[?(\d{1,4}[/-]\d{1,2}[/-]\d{2,4},?\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APMapm]{2})?)\]?\s*(?:-\s*)?([^:]+?):\s*(.*)$"
    )
    SIMPLE_CHAT_PATTERN = re.compile(r"^([^:\n]{1,40}):\s+(.+)$")

    @classmethod
    def _resolve_hint(cls, my_name_hint: Optional[str]) -> str:
        if my_name_hint and my_name_hint.strip():
            return my_name_hint.strip()
        settings = get_user_settings()
        return (settings.get("sender_match_hint") or settings.get("owner_name") or "").strip()

    @classmethod
    def _is_sender_me(cls, sender: str, hint: str) -> bool:
        if not hint:
            return False
        s_low = sender.strip().lower()
        for part in [p.strip().lower() for p in hint.split(",") if p.strip()]:
            if part in s_low or s_low == "me":
                return True
        return False

    @classmethod
    def import_file_bytes(
        cls,
        filename: str,
        raw_bytes: bytes,
        contact_id: int,
        my_name_hint: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Imports an uploaded .zip, .txt, .json, or .html chat archive directly from bytes."""
        lower = filename.lower()
        if lower.endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(raw_bytes), "r") as z:
                txt_files = [f for f in z.namelist() if f.lower().endswith(".txt") and not f.startswith("__MACOSX")]
                if txt_files:
                    with z.open(txt_files[0]) as f:
                        content = f.read().decode("utf-8", errors="ignore")
                    return cls.parse_and_store_whatsapp_text(content, contact_id, my_name_hint)
                json_files = [f for f in z.namelist() if f.lower().endswith(".json") and "message" in f.lower()]
                if json_files:
                    with z.open(json_files[0]) as f:
                        data = json.loads(f.read().decode("utf-8", errors="ignore"))
                    return cls.parse_and_store_instagram_data(data, contact_id, my_name_hint)
                html_files = [f for f in z.namelist() if f.lower().endswith(".html") and "message" in f.lower()]
                if html_files:
                    with z.open(html_files[0]) as f:
                        html_text = f.read().decode("utf-8", errors="ignore")
                    return cls.parse_and_store_instagram_html(html_text, contact_id, my_name_hint)
                return {"success": False, "error": "No .txt, Instagram .json, or .html chat found in ZIP."}
        elif lower.endswith(".json"):
            data = json.loads(raw_bytes.decode("utf-8", errors="ignore"))
            return cls.parse_and_store_instagram_data(data, contact_id, my_name_hint)
        elif lower.endswith(".html") or lower.endswith(".htm"):
            return cls.parse_and_store_instagram_html(raw_bytes.decode("utf-8", errors="ignore"), contact_id, my_name_hint)
        else:
            return cls.parse_and_store_whatsapp_text(raw_bytes.decode("utf-8", errors="ignore"), contact_id, my_name_hint)

    @classmethod
    def import_whatsapp_file(
        cls, file_path: str, contact_id: int, my_name_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """Imports a WhatsApp/Instagram export file from disk (.txt, .zip, .json, .html)."""
        with open(file_path, "rb") as f:
            raw_bytes = f.read()
        return cls.import_file_bytes(file_path, raw_bytes, contact_id, my_name_hint)

    @classmethod
    def parse_and_store_whatsapp_text(
        cls, content: str, contact_id: int, my_name_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        hint = cls._resolve_hint(my_name_hint)
        lines = content.splitlines()
        messages_to_insert = []
        current_msg = None

        system_skip = (
            "end-to-end encrypted",
            "omitted",
            "changed the subject",
            "changed the group",
            "this message was deleted",
            "you deleted this message",
        )

        for line in lines:
            line_str = line.strip()
            if not line_str:
                continue

            match = cls.WHATSAPP_PATTERN.match(line_str)
            if match:
                if current_msg:
                    messages_to_insert.append(current_msg)
                timestamp, sender, text = match.groups()
                sender = sender.strip()
                text = text.strip()

                if any(x in text.lower() for x in system_skip):
                    current_msg = None
                    continue

                current_msg = {
                    "timestamp": timestamp,
                    "sender": sender,
                    "text": text,
                    "is_from_me": cls._is_sender_me(sender, hint),
                }
            else:
                # Try simple "Sender: message" format if no WhatsApp timestamp lines matched yet
                simple = cls.SIMPLE_CHAT_PATTERN.match(line_str) if not messages_to_insert and not current_msg else None
                if simple:
                    sender, text = simple.groups()
                    messages_to_insert.append({
                        "timestamp": "pasted",
                        "sender": sender.strip(),
                        "text": text.strip(),
                        "is_from_me": cls._is_sender_me(sender, hint),
                    })
                elif current_msg:
                    current_msg["text"] += "\n" + line_str

        if current_msg:
            messages_to_insert.append(current_msg)

        return cls._store_messages(messages_to_insert, contact_id, "whatsapp")

    @classmethod
    def import_instagram_json(
        cls, json_path: str, contact_id: int, my_name_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """Imports Instagram JSON export format from disk."""
        with open(json_path, "r", encoding="utf-8", errors="ignore") as f:
            data = json.load(f)
        return cls.parse_and_store_instagram_data(data, contact_id, my_name_hint)

    @classmethod
    def parse_and_store_instagram_data(
        cls, data: Dict[str, Any], contact_id: int, my_name_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        hint = cls._resolve_hint(my_name_hint)
        raw_messages = data.get("messages", [])
        messages_to_insert = []

        # Instagram JSON stores newest first; reverse so oldest goes in first
        for m in reversed(raw_messages):
            sender = _fix_meta_mojibake(m.get("sender_name", "Unknown")).strip()
            text = _fix_meta_mojibake(m.get("content", "")).strip()
            ts_ms = m.get("timestamp_ms", 0)
            if not text:
                continue

            messages_to_insert.append(
                {
                    "timestamp": str(ts_ms),
                    "sender": sender,
                    "text": text,
                    "is_from_me": cls._is_sender_me(sender, hint),
                }
            )

        return cls._store_messages(messages_to_insert, contact_id, "instagram")

    @classmethod
    def parse_and_store_instagram_html(
        cls, html_content: str, contact_id: int, my_name_hint: Optional[str] = None
    ) -> Dict[str, Any]:
        """Parses Meta Instagram HTML message export."""
        hint = cls._resolve_hint(my_name_hint)
        parser = _InstagramHTMLParser()
        parser.feed(html_content)
        messages_to_insert = []
        for m in reversed(parser.messages):
            sender = m["sender"].strip()
            text = m["text"].strip()
            if not text:
                continue
            messages_to_insert.append(
                {
                    "timestamp": m["timestamp"],
                    "sender": sender,
                    "text": text,
                    "is_from_me": cls._is_sender_me(sender, hint),
                }
            )
        return cls._store_messages(messages_to_insert, contact_id, "instagram")

    @classmethod
    def _store_messages(
        cls, messages: List[Dict[str, Any]], contact_id: int, platform: str
    ) -> Dict[str, Any]:
        conn = get_db_connection()
        cursor = conn.cursor()
        inserted_count = 0
        skipped_count = 0
        detected_senders = set()
        sent_by_me_count = 0

        for m in messages:
            detected_senders.add(m["sender"])
            if m["is_from_me"]:
                sent_by_me_count += 1
            msg_hash = hashlib.md5(
                f"{contact_id}:{m['timestamp']}:{m['sender']}:{m['text']}".encode("utf-8")
            ).hexdigest()
            try:
                cursor.execute(
                    """
                    INSERT INTO imported_messages (contact_id, sender, text, timestamp, platform, message_hash, is_from_me)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        contact_id,
                        m["sender"],
                        m["text"],
                        m["timestamp"],
                        platform,
                        msg_hash,
                        1 if m["is_from_me"] else 0,
                    ),
                )
                inserted_count += 1
            except Exception:
                skipped_count += 1

        conn.commit()
        conn.close()

        return {
            "success": True,
            "total_parsed": len(messages),
            "inserted": inserted_count,
            "duplicates_skipped": skipped_count,
            "sent_by_me_count": sent_by_me_count,
            "detected_senders": sorted(list(detected_senders))[:10],
        }

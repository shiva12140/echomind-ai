"""
EchoMind AI Database Engine
Local, lightweight SQLite database with full-text search (FTS5), dynamic contacts,
user settings, relationship memories, and clean cascade deletion.
"""
import sqlite3
from typing import List, Dict, Any, Optional
from app.core.config import DB_PATH, DEFAULT_OWNER_SETTINGS


def get_db_connection() -> sqlite3.Connection:
    """Returns a SQLite connection with Row factory and foreign key cascades enabled."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Initializes SQLite tables, FTS5 search indexes, and default owner settings."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # User Settings table (owner identity & preferences)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS user_settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL DEFAULT '',
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    for key, val in DEFAULT_OWNER_SETTINGS.items():
        cursor.execute(
            "INSERT OR IGNORE INTO user_settings (key, value) VALUES (?, ?)",
            (key, val),
        )

    # Contacts table (allowlist)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS contacts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        display_name TEXT UNIQUE NOT NULL,
        whatsapp_partner_name TEXT DEFAULT '',
        platform TEXT NOT NULL DEFAULT 'whatsapp',
        relationship TEXT NOT NULL DEFAULT 'friend',
        preferred_language TEXT DEFAULT 'hinglish',
        tone TEXT DEFAULT 'natural',
        notes TEXT DEFAULT '',
        allow_analysis BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Migration guard if upgrading an older schema
    cols = [r["name"] for r in cursor.execute("PRAGMA table_info(contacts)").fetchall()]
    if "whatsapp_partner_name" not in cols:
        cursor.execute("ALTER TABLE contacts ADD COLUMN whatsapp_partner_name TEXT DEFAULT ''")

    # Imported messages table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS imported_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contact_id INTEGER NOT NULL,
        sender TEXT NOT NULL,
        text TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        platform TEXT NOT NULL,
        message_hash TEXT UNIQUE NOT NULL,
        is_from_me BOOLEAN NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (contact_id) REFERENCES contacts (id) ON DELETE CASCADE
    )
    """)

    # Full text search index for fast retrieval
    cursor.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS messages_fts USING fts5(
        text,
        sender,
        content='imported_messages',
        content_rowid='id'
    )
    """)

    # Triggers for FTS sync (insert & delete)
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS messages_ai AFTER INSERT ON imported_messages BEGIN
        INSERT INTO messages_fts(rowid, text, sender) VALUES (new.id, new.text, new.sender);
    END;
    """)
    cursor.execute("""
    CREATE TRIGGER IF NOT EXISTS messages_ad AFTER DELETE ON imported_messages BEGIN
        INSERT INTO messages_fts(messages_fts, rowid, text, sender) VALUES ('delete', old.id, old.text, old.sender);
    END;
    """)

    # Style profiles
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS style_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contact_id INTEGER UNIQUE NOT NULL,
        profile_json TEXT NOT NULL,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (contact_id) REFERENCES contacts (id) ON DELETE CASCADE
    )
    """)

    # Drafts inbox
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS drafts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contact_id INTEGER NOT NULL,
        platform TEXT NOT NULL,
        incoming_text TEXT NOT NULL,
        recommended_draft TEXT NOT NULL,
        alternative_drafts_json TEXT DEFAULT '[]',
        tone TEXT DEFAULT 'natural',
        status TEXT DEFAULT 'pending', -- pending, copied, inserted, discarded, approved_example
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (contact_id) REFERENCES contacts (id) ON DELETE CASCADE
    )
    """)

    # Daily intelligence reports
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_date TEXT UNIQUE NOT NULL,
        content_json TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Memory table (ground-truth facts, preferences, and AI-calibrated style rules)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS memories (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        contact_id INTEGER NOT NULL,
        category TEXT NOT NULL, -- fact, preference, important_date, style_rule, ai_style_dna
        content TEXT NOT NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (contact_id) REFERENCES contacts (id) ON DELETE CASCADE
    )
    """)

    conn.commit()
    conn.close()


# User Settings Queries
def get_user_settings() -> Dict[str, str]:
    conn = get_db_connection()
    rows = conn.execute("SELECT key, value FROM user_settings").fetchall()
    conn.close()
    settings = dict(DEFAULT_OWNER_SETTINGS)
    for r in rows:
        settings[r["key"]] = r["value"]
    return settings


def update_user_settings(updates: Dict[str, Any]) -> Dict[str, str]:
    conn = get_db_connection()
    cursor = conn.cursor()
    allowed_keys = {"owner_name", "sender_match_hint", "global_style_notes"}
    for k, v in updates.items():
        if k in allowed_keys and v is not None:
            cursor.execute(
                """
                INSERT INTO user_settings (key, value, updated_at)
                VALUES (?, ?, CURRENT_TIMESTAMP)
                ON CONFLICT(key) DO UPDATE SET
                    value = excluded.value,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (k, str(v).strip()),
            )
    conn.commit()
    conn.close()
    return get_user_settings()


# Contact Queries
def list_contacts() -> List[Dict[str, Any]]:
    conn = get_db_connection()
    rows = conn.execute("SELECT * FROM contacts ORDER BY id ASC").fetchall()
    contacts = [dict(r) for r in rows]
    conn.close()
    return contacts


def get_contact_by_id(contact_id: int) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM contacts WHERE id = ?", (contact_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_contact_by_name(name: str) -> Optional[Dict[str, Any]]:
    conn = get_db_connection()
    row = conn.execute("SELECT * FROM contacts WHERE display_name = ?", (name,)).fetchone()
    conn.close()
    return dict(row) if row else None


def create_contact(
    display_name: str,
    platform: str = "whatsapp",
    relationship: str = "friend",
    preferred_language: str = "hinglish",
    tone: str = "natural",
    notes: str = "",
    allow_analysis: bool = True,
    whatsapp_partner_name: str = "",
) -> Dict[str, Any]:
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO contacts (
            display_name, whatsapp_partner_name, platform, relationship,
            preferred_language, tone, notes, allow_analysis
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            display_name.strip(),
            whatsapp_partner_name.strip() or display_name.strip(),
            platform.strip().lower(),
            relationship.strip().lower(),
            preferred_language.strip().lower(),
            tone.strip().lower(),
            notes.strip(),
            1 if allow_analysis else 0,
        ),
    )
    cid = cursor.lastrowid
    conn.commit()
    conn.close()
    return get_contact_by_id(cid) or {}


def update_contact(contact_id: int, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    allowed = {
        "display_name",
        "whatsapp_partner_name",
        "platform",
        "relationship",
        "preferred_language",
        "tone",
        "notes",
        "allow_analysis",
    }
    sets = []
    params = []
    for k, v in updates.items():
        if k in allowed and v is not None:
            sets.append(f"{k} = ?")
            if k == "allow_analysis":
                params.append(1 if v else 0)
            else:
                params.append(str(v).strip())
    if not sets:
        return get_contact_by_id(contact_id)

    sets.append("updated_at = CURRENT_TIMESTAMP")
    params.append(contact_id)

    conn = get_db_connection()
    conn.execute(f"UPDATE contacts SET {', '.join(sets)} WHERE id = ?", params)
    conn.commit()
    conn.close()
    return get_contact_by_id(contact_id)


def delete_contact(contact_id: int) -> bool:
    """Completely deletes a contact and all locally retained messages, memories, style profile, and drafts."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM drafts WHERE contact_id = ?", (contact_id,))
    cursor.execute("DELETE FROM memories WHERE contact_id = ?", (contact_id,))
    cursor.execute("DELETE FROM style_profiles WHERE contact_id = ?", (contact_id,))
    cursor.execute("DELETE FROM imported_messages WHERE contact_id = ?", (contact_id,))
    cursor.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
    deleted = cursor.rowcount > 0
    conn.commit()
    conn.close()
    return deleted

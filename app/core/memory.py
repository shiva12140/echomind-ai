"""
EchoMind AI Memory & Context Engine
Handles short-term active chat memory, long-term relationship memory,
AI-calibrated style DNA, and human-approved example learning.
"""
from typing import List, Dict, Any
from app.core.database import get_db_connection


class MemoryEngine:
    """Manages hierarchical memory for contacts without requiring local embeddings."""

    @staticmethod
    def get_recent_context(contact_id: int, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieves the most recent imported messages for a contact in chronological order."""
        conn = get_db_connection()
        rows = conn.execute(
            """
            SELECT sender, text, timestamp, is_from_me
            FROM imported_messages
            WHERE contact_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (contact_id, limit),
        ).fetchall()
        conn.close()
        return [dict(r) for r in reversed(rows)]

    @staticmethod
    def get_sample_voice_exchanges(contact_id: int, owner_name: str, contact_name: str, limit: int = 24) -> str:
        """
        Extracts real conversational exchanges from imported history (balanced slice)
        so the AI model sees authentic phrasing, spelling, and cadence in action.
        """
        conn = get_db_connection()
        total = conn.execute(
            "SELECT COUNT(*) as c FROM imported_messages WHERE contact_id = ?",
            (contact_id,),
        ).fetchone()["c"]
        if total == 0:
            conn.close()
            return ""

        # Take recent messages for current tone + some from mid-history if large archive
        rows = conn.execute(
            """
            SELECT text, is_from_me
            FROM imported_messages
            WHERE contact_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (contact_id, limit),
        ).fetchall()
        conn.close()

        lines = []
        for r in reversed(rows):
            speaker = owner_name if r["is_from_me"] else contact_name
            txt = (r["text"] or "").strip()
            if txt and len(txt) <= 220:
                lines.append(f"{speaker}: {txt}")
        return "\n".join(lines[-limit:])

    @staticmethod
    def search_relevant_history(contact_id: int, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """Uses SQLite FTS5 full-text search to find contextually relevant past conversations."""
        clean_query = "".join(c for c in query if c.isalnum() or c.isspace()).strip()
        if not clean_query:
            return []
        conn = get_db_connection()
        try:
            # Build OR query safely from meaningful tokens
            tokens = [t for t in clean_query.split() if len(t) >= 3][:4]
            if not tokens:
                conn.close()
                return []
            fts_query = " OR ".join(tokens)
            rows = conn.execute(
                """
                SELECT m.sender, m.text, m.timestamp, m.is_from_me
                FROM messages_fts f
                JOIN imported_messages m ON f.rowid = m.id
                WHERE m.contact_id = ? AND messages_fts MATCH ?
                LIMIT ?
                """,
                (contact_id, fts_query, limit),
            ).fetchall()
            conn.close()
            return [dict(r) for r in rows]
        except Exception:
            conn.close()
            return []

    @staticmethod
    def get_contact_memories(contact_id: int) -> List[Dict[str, Any]]:
        """Retrieves long-term facts, preferences, and style DNA for a contact."""
        conn = get_db_connection()
        rows = conn.execute(
            """
            SELECT id, category, content, created_at
            FROM memories
            WHERE contact_id = ?
            ORDER BY id ASC
            """,
            (contact_id,),
        ).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    @staticmethod
    def add_memory(contact_id: int, category: str, content: str) -> int:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO memories (contact_id, category, content)
            VALUES (?, ?, ?)
            """,
            (contact_id, category.strip(), content.strip()),
        )
        mem_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return mem_id

    @staticmethod
    def delete_memory(memory_id: int) -> bool:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        deleted = cursor.rowcount > 0
        conn.commit()
        conn.close()
        return deleted

    @staticmethod
    def upsert_ai_style_dna(contact_id: int, dna_summary: str) -> int:
        """Replaces prior AI-learned style DNA for a contact so calibration stays crisp."""
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "DELETE FROM memories WHERE contact_id = ? AND category = 'ai_style_dna'",
            (contact_id,),
        )
        cursor.execute(
            "INSERT INTO memories (contact_id, category, content) VALUES (?, 'ai_style_dna', ?)",
            (contact_id, dna_summary.strip()),
        )
        mem_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return mem_id

    @staticmethod
    def save_approved_example(contact_id: int, incoming_text: str, approved_reply: str) -> int:
        """Saves a user-approved or edited reply as a preferred style reference."""
        rule_content = f"When incoming is: '{incoming_text[:100]}', preferred reply style: '{approved_reply}'"
        return MemoryEngine.add_memory(contact_id, "style_rule", rule_content)

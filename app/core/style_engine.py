"""
EchoMind AI Personal Writing-Style Engine
Extracts statistical communication patterns from imported chats and performs
deep Antigravity Cloud AI persona calibration tailored to each contact.
"""
import re
import json
from collections import Counter
from typing import Dict, Any
from app.core.database import get_db_connection, get_contact_by_id, get_user_settings
from app.core.memory import MemoryEngine
from app.core.intelligence import AntigravityIntelligenceBridge


class StyleEngine:
    """Extracts empirical stylistic DNA from user's messages for a specific contact."""

    EMOJI_REGEX = re.compile(
        r"[\U0001F300-\U0001F9FF]|[\U00002600-\U000027BF]|[\U0001F600-\U0001F64F]|[\U0001F680-\U0001F6FF]"
    )

    @classmethod
    def build_profile_for_contact(cls, contact_id: int) -> Dict[str, Any]:
        conn = get_db_connection()
        rows = conn.execute(
            """
            SELECT text, timestamp
            FROM imported_messages
            WHERE contact_id = ? AND is_from_me = 1
            """,
            (contact_id,),
        ).fetchall()

        if not rows:
            conn.close()
            return {
                "contact_id": contact_id,
                "total_sent_analyzed": 0,
                "avg_words_per_message": 0,
                "top_emojis": [],
                "top_vocabulary": [],
                "cadence": "uncalibrated",
                "note": "Import a chat archive to calibrate writing style.",
            }

        messages = [r["text"] for r in rows if (r["text"] or "").strip()]
        total_msgs = len(messages)

        # Word Length Statistics
        lens = [len(m.split()) for m in messages]
        avg_words = round(sum(lens) / max(1, total_msgs), 2)
        pct_short = round((sum(1 for l in lens if l <= 3) / max(1, total_msgs)) * 100, 1)
        pct_medium = round((sum(1 for l in lens if l <= 6) / max(1, total_msgs)) * 100, 1)

        # Emoji Frequencies
        all_text = " ".join(messages)
        emojis = cls.EMOJI_REGEX.findall(all_text)
        top_emojis = [e[0] for e in Counter(emojis).most_common(10)]

        # Vocabulary & Frequent Slang/Spellings
        words = re.findall(r"\b[a-zA-Z]{2,}\b", all_text.lower())
        word_counts = Counter(words)
        top_words = [w[0] for w in word_counts.most_common(30)]

        # Track common Roman Hindi / English contractions if present
        hinglish_markers = [
            "nhi", "nahi", "kr", "kar", "mai", "main", "yrr", "yaar", "bs", "bas",
            "bta", "bata", "mt", "mat", "sb", "sab", "ha", "haan", "hu", "hun",
            "kya", "kyu", "kyun", "bro", "bhai", "bc", "sale", "lol", "omg",
        ]
        quirks = {term: word_counts[term] for term in hinglish_markers if word_counts[term] > 0}

        profile = {
            "contact_id": contact_id,
            "total_sent_analyzed": total_msgs,
            "avg_words_per_message": avg_words,
            "burst_metrics": {
                "pct_under_3_words": f"{pct_short}%",
                "pct_under_6_words": f"{pct_medium}%",
            },
            "top_emojis": top_emojis,
            "top_vocabulary": top_words[:20],
            "phonetic_quirks": quirks,
            "cadence": "ultra_short_bursts" if avg_words < 7 else "standard_chat",
        }

        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO style_profiles (contact_id, profile_json, updated_at)
            VALUES (?, ?, CURRENT_TIMESTAMP)
            ON CONFLICT(contact_id) DO UPDATE SET
                profile_json = excluded.profile_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (contact_id, json.dumps(profile)),
        )
        conn.commit()
        conn.close()

        return profile

    @classmethod
    def get_style_profile(cls, contact_id: int) -> Dict[str, Any]:
        conn = get_db_connection()
        row = conn.execute(
            "SELECT profile_json FROM style_profiles WHERE contact_id = ?",
            (contact_id,),
        ).fetchone()
        conn.close()
        if row:
            return json.loads(row["profile_json"])
        return cls.build_profile_for_contact(contact_id)

    @classmethod
    def calibrate_persona_with_ai(cls, contact_id: int) -> Dict[str, Any]:
        """
        Uses Antigravity Cloud AI to inspect real imported conversation excerpts and
        distill an exact persona & texting DNA summary for this contact.
        """
        contact = get_contact_by_id(contact_id)
        if not contact:
            return {"success": False, "error": "Contact not found."}

        profile = cls.build_profile_for_contact(contact_id)
        settings = get_user_settings()
        owner_name = settings.get("owner_name", "Owner")

        exchanges = MemoryEngine.get_sample_voice_exchanges(
            contact_id, owner_name, contact["display_name"], limit=45
        )
        if not exchanges:
            return {
                "success": False,
                "error": "No imported messages found for this contact yet. Import a chat export first.",
            }

        prompt = f"""
Analyze how {owner_name} actually texts {contact['display_name']} (relationship: {contact['relationship']}).

Empirical Stats:
- Avg words/message: {profile.get('avg_words_per_message')}
- Cadence: {profile.get('cadence')}
- Top emojis: {', '.join(profile.get('top_emojis', []))}
- Spelling quirks: {json.dumps(profile.get('phonetic_quirks', {}))}

Actual Conversation Excerpt:
{exchanges}

Write a concise bulleted style guide (max 8 short bullet points) capturing ONLY what is genuinely observed in {owner_name}'s messages:
1. Exact language mix & Roman spellings (e.g., nhi vs nahi, kr vs kar)
2. Tone, humor, teasing vs seriousness, swearing habits (if any)
3. Signature nicknames or pet names {owner_name} actually uses (write 'None observed' if none)
4. Reply rhythm (1-line vs multi-bubble) & punctuation/emoji habits
5. Key ongoing relationship context / facts visible in this chat.

Do not invent anything not present in the messages. Return plain concise bullets.
"""
        res = AntigravityIntelligenceBridge.query_antigravity(prompt, timeout_seconds=25)
        if res.get("success") and res.get("content"):
            dna = res["content"].strip()
            MemoryEngine.upsert_ai_style_dna(contact_id, dna)
            return {"success": True, "ai_style_dna": dna, "profile": profile}

        return {
            "success": True,
            "ai_style_dna": None,
            "profile": profile,
            "warning": res.get("error", "Statistical profile updated; connect Antigravity for deep AI calibration."),
        }

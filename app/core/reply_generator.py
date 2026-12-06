"""
EchoMind AI Personalized Reply Generator (Dynamic Multi-User Edition)
Zero hardcoded third-party personas. Learns purely from the owner's uploaded
chats, contact relationship notes, ground-truth memories, and live chat history.
"""
import json
import re
import random
from typing import Dict, Any, List
from app.core.database import get_db_connection, get_contact_by_id, get_user_settings
from app.core.memory import MemoryEngine
from app.core.style_engine import StyleEngine
from app.core.intelligence import AntigravityIntelligenceBridge
from app.core.security import security_controller


class ReplyGenerator:
    """Generates authentic, unforced replies matching the owner's exact voice."""

    @classmethod
    def get_recent_drafts(cls, contact_id: int, limit: int = 8) -> List[str]:
        """Fetches recently generated drafts to prevent repetitive fallback replies."""
        try:
            conn = get_db_connection()
            rows = conn.execute(
                "SELECT recommended_draft FROM drafts WHERE contact_id = ? ORDER BY id DESC LIMIT ?",
                (contact_id, limit),
            ).fetchall()
            conn.close()
            return [r[0].strip() for r in rows if r and r[0]]
        except Exception:
            return []

    @classmethod
    def _build_offline_fallback(
        cls,
        relationship: str,
        tone: str,
        incoming_lower: str,
        recent_drafts: List[str],
    ) -> tuple:
        """
        Generates a natural, non-repetitive fallback draft when Antigravity Cloud
        is offline or unreachable, tailored cleanly by relationship & incoming trigger.
        """
        is_romantic = relationship in ("girlfriend", "boyfriend", "partner", "spouse") or tone == "romantic"
        is_bro = relationship in ("best_friend", "bro", "brother") or tone == "bro"

        candidates = []

        if is_romantic:
            if any(k in incoming_lower for k in ["kha", "khana", "khaya", "food", "dinner", "lunch"]):
                candidates = [
                    ("Akele akele kha rhi 🫠\nMere liye bhi bacha lena", "Sahi hai\nAaram se khao", "Tune kya khaya aaj?"),
                    ("Badiya hai\nKaisa laga khana?", "Acha chalo sahi hai\nTime pe kha liya karo", "Mujhe bhi bhej thoda 😭"),
                ]
            elif any(k in incoming_lower for k in ["so rhi", "neend", "sone", "good night", "thak", "sleep"]):
                candidates = [
                    ("Ha soja aaram se\nGood night 🫂", "Phone side rakh ab\nChup chap soja", "Neend aa rhi to soja jaldi\nKal baat krte hai"),
                    ("Rest kr achhe se\nGood night", "Soja pgl\nSubah baat krte hai", "Thik hai rest kr le\nLate ho gya ab"),
                ]
            elif any(k in incoming_lower for k in ["tabiyat", "dard", "fever", "medicine", "dawai", "bimar", "headache", "sick"]):
                candidates = [
                    ("Tabiyat kaisi hai ab?\nDawai li na time pe?", "Proper rest kr abhi\nFaltu stress mt le", "Kya ho gya?\nTake care yrr"),
                    ("Dawai leke so ja thodi der\nAaram milega", "Kuch khaya tune?\nKhali pet dawai mt lena", "Jyada screen mt dekh abhi\nRest kr"),
                ]
            elif any(k in incoming_lower for k in ["kaha", "kidhar", "kya hua", "kya kr", "kya chal"]):
                candidates = [
                    ("Yhi hu\nTu bta kya scene hai", "Kuch nhi bs free baitha tha\nTu bta kya kr rhi", "Yhi room pe hu\nBta kya hua?"),
                    ("Abhi thoda kaam kr rha tha\nTu bta kaisi hai", "Bs chill kr rha\nTu kaha hai?", "Kuch khaas nhi\nAur bta naya kya hai"),
                ]
            elif any(k in incoming_lower for k in ["acha", "achha", "hmm", "ok", "yup", "yep", "wow"]):
                candidates = [
                    ("Itna dry reply 😭\nAur bta kya chal rha?", "Bs itna hi?\nAage bol kuch", "Hmm krke cool mt ban 🤣\nBta kya kr rhi"),
                    ("Acha ji\nAur din kaisa gya aaj?", "Bss acha?\nKuch aur bhi bta", "Kya scene hai aaj ka\nBta jaldi"),
                ]
            elif any(k in incoming_lower for k in ["sad", "ro rhi", "tension", "upset", "mood off", "miss"]):
                candidates = [
                    ("Kya hua bta mujhe\nFaltu tension mt le", "Mai hu na\nShant ho ja pehle", "Overthink mt kr yrr\nCall kru kya?"),
                    ("Kya baat hui?\nAaram se bta sab", "Mood kyu off hai\nBta jaldi", "Faltu dimag mt lga\nSab thik ho jayega"),
                ]
            else:
                candidates = [
                    ("Aur bta kya kr rhi?\nSab thik?", "Sun ek baat bta\nDin kaisa tha aaj?", "Bore ho rha tha\nAcha kiya message kr diya"),
                    ("Thik hai\nAur kuch naya bta", "Sahi hai yrr\nAage kya plan hai?", "Bta kya chal rha hai abhi"),
                ]
        elif is_bro:
            candidates = [
                ("Arre bhai\nKya scene hai bta", "Bol kya hua\nCall pe aana hai?", "Haan bol bhai\nKaam ki baat bta"),
                ("Kaha gayab hai sale\nScene bta", "Ruk 5 min de\nCheck krke batata hu", "Thik hai bhai\nDekhte hai kya krna hai"),
                ("Sahi bol rha tu\nAage kya plan hai", "Chill maar\nHo jayega sab set", "Free hoke call krta hu"),
            ]
        else:
            candidates = [
                ("Haan bhai bol kya scene hai", "Acha thik hai\nCheck krke batata hu", "Free hoke call ya text krta hu"),
                ("Sahi hai\nBatao aage kya krna hai", "Samajh gya\nThodi der mein batata hu", "Thik hai no problem"),
            ]

        chosen = None
        for c in candidates:
            if c[0] not in recent_drafts:
                chosen = c
                break
        if not chosen:
            chosen = random.choice(candidates)

        return (
            chosen[0],
            chosen[1] if len(chosen) > 1 else "",
            chosen[2] if len(chosen) > 2 else "",
        )

    @classmethod
    def generate_reply(
        cls,
        contact_id: int,
        incoming_message: str,
        tone_override: str = "natural",
        custom_instruction: str = "",
        live_context: str = "",
    ) -> Dict[str, Any]:
        if not security_controller.is_operational:
            return {"success": False, "error": "System is paused or in emergency stop."}

        contact = get_contact_by_id(contact_id)
        if not contact:
            return {"success": False, "error": f"Contact ID {contact_id} not found."}

        settings = get_user_settings()
        owner_name = settings.get("owner_name") or "Me"
        global_style_notes = settings.get("global_style_notes", "")

        # 1. Sanitize incoming text against prompt injection
        clean_incoming = security_controller.sanitize_untrusted_input(incoming_message)

        # 2. Retrieve conversation history (prefer live WhatsApp context, else imported chats)
        if live_context:
            context_lines = [l.strip() for l in live_context.splitlines() if l.strip()]
            history_text = "\n".join(context_lines[-20:])
        else:
            recent_history = MemoryEngine.get_recent_context(contact_id, limit=18)
            history_text = "\n".join(
                [
                    f"{owner_name if m['is_from_me'] else contact['display_name']}: {m['text']}"
                    for m in recent_history
                ]
            )

        # Pull representative historical voice examples & search hits when live context is running
        voice_samples = MemoryEngine.get_sample_voice_exchanges(
            contact_id, owner_name, contact["display_name"], limit=14
        )
        fts_hits = MemoryEngine.search_relevant_history(contact_id, clean_incoming, limit=4)
        fts_text = "\n".join(
            [f"- {'Me' if h['is_from_me'] else contact['display_name']}: {h['text']}" for h in fts_hits]
        )

        # 3. Memories + Statistical Style Profile
        memories = MemoryEngine.get_contact_memories(contact_id)
        ai_dna_entries = [m["content"] for m in memories if m["category"] == "ai_style_dna"]
        fact_entries = [f"- [{m['category']}] {m['content']}" for m in memories if m["category"] != "ai_style_dna"]

        style_profile = StyleEngine.get_style_profile(contact_id)
        style_stats_block = ""
        if style_profile.get("total_sent_analyzed", 0) > 0:
            style_stats_block = (
                f"- Avg message length: {style_profile.get('avg_words_per_message')} words "
                f"({style_profile.get('cadence')})\n"
                f"- Preferred emojis: {' '.join(style_profile.get('top_emojis', [])[:6]) or 'sparingly'}\n"
                f"- Frequent words/spellings: {', '.join(style_profile.get('top_vocabulary', [])[:15])}"
            )

        # 4. Construct Grounded System Prompt
        relationship = contact.get("relationship", "friend")
        effective_tone = tone_override if tone_override and tone_override != "natural" else contact.get("tone", "natural")

        anti_cringe_rules = """
- ANTI-CRINGE & AUTHENTICITY RULES:
  * Never write robotic, overly poetic, Bollywood rom-com, or customer-support-style replies.
  * Mirror the user's real vocabulary, spelling habits (e.g., Hinglish contractions if used), and casual energy.
  * Never invent fake real-world promises (like 'kal milne aa raha') unless ground-truth context supports it.
  * MULTI-TOPIC HANDLING: If the incoming burst contains 2-3 separate questions/topics, answer EACH topic with a separate short bubble (separated by newline).
  * CADENCE: Keep each bubble short and punchy (typically 2 to 8 words per bubble, matching the user's learned cadence).
"""
        if relationship in ("girlfriend", "boyfriend", "partner", "spouse"):
            rel_guidance = (
                f"You are {owner_name} replying to your partner {contact['display_name']}. "
                "Keep the tone warm, natural, slightly playful/caring in the user's real voice—never artificial."
            )
        elif relationship in ("best_friend", "bro", "brother"):
            rel_guidance = (
                f"You are {owner_name} replying to your close friend/bro {contact['display_name']}. "
                "Keep it raw, casual, authentic friend banter matching the user's real voice."
            )
        elif relationship == "professional":
            rel_guidance = (
                f"You are {owner_name} replying to a professional contact {contact['display_name']}. "
                "Keep it clear, polite, concise, and helpful."
            )
        else:
            rel_guidance = (
                f"You are {owner_name} replying to {contact['display_name']} ({relationship}). "
                "Match the relationship dynamic shown in the chat history."
            )

        system_prompt = f"""
You are {owner_name}, drafting a personal reply on {contact['platform'].upper()}.
{rel_guidance}

[CONTACT CONFIG]
- Contact: {contact['display_name']} ({relationship})
- Preferred Language: {contact.get('preferred_language', 'hinglish')}
- Tone Mode: {effective_tone}
- Notes: {contact.get('notes') or 'None'}
{('- Global Owner Style Notes: ' + global_style_notes) if global_style_notes else ''}

[LEARNED STATISTICAL STYLE]
{style_stats_block or 'No chat archive imported yet; keep replies short, natural, casual.'}

[LEARNED AI STYLE DNA]
{chr(10).join(ai_dna_entries) if ai_dna_entries else 'Not yet calibrated; infer tone directly from examples below.'}

{anti_cringe_rules}

[STRICT OUTPUT FORMAT]
Return ONLY a valid JSON object:
{{
  "recommended_draft": "1 to 3 short text bubbles separated by newline",
  "alternative_1": "Alternate short variation",
  "alternative_2": "Alternate short variation"
}}
No markdown fences, no commentary, valid JSON only.
"""

        user_content = f"""
Ground-Truth Facts & Memories:
{chr(10).join(fact_entries[:10]) if fact_entries else 'None recorded.'}

Sample Past Voice Exchanges (How {owner_name} actually texts {contact['display_name']}):
{voice_samples or 'None yet.'}

{('Relevant Past Snippets:' + chr(10) + fts_text) if fts_text else ''}

Recent Live Conversation Context:
{history_text or 'No recent context.'}

Latest Message(s) from {contact['display_name']} to reply to right now:
"{clean_incoming}"

Additional Instruction: {custom_instruction or effective_tone}

Draft {owner_name}'s exact reply now:
"""

        # 5. Query Antigravity Cloud AI
        response = AntigravityIntelligenceBridge.query_antigravity(
            f"{system_prompt}\n\n{user_content}",
            timeout_seconds=25,
        )

        recommended = ""
        alt1 = ""
        alt2 = ""
        ai_used = False

        if response.get("success") and response.get("content"):
            raw_text = response["content"].strip()
            json_match = re.search(r"\{[\s\S]*\}", raw_text)
            if json_match:
                try:
                    data = json.loads(json_match.group(0))
                    recommended = (data.get("recommended_draft") or "").strip()
                    alt1 = (data.get("alternative_1") or "").strip()
                    alt2 = (data.get("alternative_2") or "").strip()
                    if recommended:
                        ai_used = True
                except Exception:
                    pass

        # 6. Anti-Repetitive Offline Fallback
        recent_drafts = cls.get_recent_drafts(contact_id, limit=8)
        if not recommended or (not ai_used and recommended in recent_drafts):
            recommended, alt1, alt2 = cls._build_offline_fallback(
                relationship, effective_tone, clean_incoming.lower(), recent_drafts
            )

        # 7. Store Draft Locally
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO drafts (contact_id, platform, incoming_text, recommended_draft, alternative_drafts_json, tone, status)
            VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """,
            (
                contact_id,
                contact["platform"],
                clean_incoming,
                recommended,
                json.dumps([alt1, alt2]),
                effective_tone,
            ),
        )
        draft_id = cursor.lastrowid
        conn.commit()
        conn.close()

        return {
            "success": True,
            "draft_id": draft_id,
            "contact_name": contact["display_name"],
            "recommended_draft": recommended,
            "alternatives": [a for a in (alt1, alt2) if a],
            "ai_powered": ai_used,
            "status": "pending",
        }

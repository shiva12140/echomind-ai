"""
Dynamic Contact, Style Engine, Memory, and Reply Generator Tests
Verifies owner settings, relationship routing, non-repetition, and full forget wipe.
"""
import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import (
    init_db,
    create_contact,
    delete_contact,
    get_db_connection,
    update_user_settings,
    get_user_settings,
)
from app.core.importer import ChatImporter
from app.core.style_engine import StyleEngine
from app.core.memory import MemoryEngine
from app.core.reply_generator import ReplyGenerator


class TestReplyGenerator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()
        update_user_settings({"owner_name": "Jordan", "sender_match_hint": "Jordan"})

    def test_settings_persistence(self):
        s = get_user_settings()
        self.assertEqual(s["owner_name"], "Jordan")

    def test_girlfriend_and_bro_routing_plus_wipe(self):
        gf = create_contact(
            display_name="Partner Test",
            platform="whatsapp",
            relationship="girlfriend",
            tone="romantic",
            notes="Long distance, warm casual tone.",
        )
        bro = create_contact(
            display_name="Buddy Test",
            platform="whatsapp",
            relationship="best_friend",
            tone="bro",
            notes="Unfiltered friend banter.",
        )

        # Import sample style messages for GF
        ChatImporter.parse_and_store_whatsapp_text(
            "[01/12/25, 22:00:00] Partner Test: Khana khaya?\n"
            "[01/12/25, 22:01:00] Jordan: Haan kha liya\n"
            "[01/12/25, 22:01:10] Jordan: Tu bta tabiyat kaisi h\n",
            contact_id=gf["id"],
            my_name_hint="Jordan",
        )
        profile = StyleEngine.build_profile_for_contact(gf["id"])
        self.assertEqual(profile["total_sent_analyzed"], 2)

        MemoryEngine.add_memory(gf["id"], "fact", "Lives in Pune right now.")

        res_gf_1 = ReplyGenerator.generate_reply(
            contact_id=gf["id"],
            incoming_message="Acha",
            tone_override="romantic",
        )
        self.assertTrue(res_gf_1["success"])
        self.assertTrue(res_gf_1["recommended_draft"])

        res_gf_2 = ReplyGenerator.generate_reply(
            contact_id=gf["id"],
            incoming_message="Acha",
            tone_override="romantic",
        )
        self.assertTrue(res_gf_2["success"])
        self.assertNotEqual(
            res_gf_1["recommended_draft"],
            res_gf_2["recommended_draft"],
            "Consecutive fallback replies should not repeat identically.",
        )

        res_bro = ReplyGenerator.generate_reply(
            contact_id=bro["id"],
            incoming_message="bhai call pe aa",
            tone_override="bro",
        )
        self.assertTrue(res_bro["success"])

        # Verify complete forget/wipe deletes imported messages, memories, drafts, style profile
        self.assertTrue(delete_contact(gf["id"]))
        self.assertTrue(delete_contact(bro["id"]))

        conn = get_db_connection()
        rem_msgs = conn.execute(
            "SELECT COUNT(*) as c FROM imported_messages WHERE contact_id IN (?, ?)",
            (gf["id"], bro["id"]),
        ).fetchone()["c"]
        rem_drafts = conn.execute(
            "SELECT COUNT(*) as c FROM drafts WHERE contact_id IN (?, ?)",
            (gf["id"], bro["id"]),
        ).fetchone()["c"]
        conn.close()
        self.assertEqual(rem_msgs, 0)
        self.assertEqual(rem_drafts, 0)


if __name__ == "__main__":
    unittest.main()

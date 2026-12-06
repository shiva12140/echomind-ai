"""
Chat Importer & Parser Tests
Verifies WhatsApp TXT/ZIP, Instagram JSON/HTML, mojibake decoding, and attribution.
"""
import io
import json
import os
import tempfile
import unittest
import zipfile
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.database import init_db, create_contact, delete_contact, get_db_connection
from app.core.importer import ChatImporter


class TestImporter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        init_db()

    def test_parse_whatsapp_text_and_dedup(self):
        c = create_contact("Maya Test", platform="whatsapp", relationship="girlfriend")
        cid = c["id"]
        try:
            synthetic_chat = """
[29/11/25, 02:40:00] Maya Test: Hey dinner kr liya kya?
[29/11/25, 02:40:15] Jordan: Haan kr liya
[29/11/25, 02:40:18] Jordan: Tu bta tabiyat kaisi hai
[29/11/25, 02:40:30] Maya Test: Better hu abhi
[29/11/25, 02:40:45] Jordan: Sahi hai proper rest kr
"""
            res = ChatImporter.parse_and_store_whatsapp_text(
                synthetic_chat, contact_id=cid, my_name_hint="Jordan"
            )
            self.assertTrue(res["success"])
            self.assertEqual(res["total_parsed"], 5)
            self.assertEqual(res["sent_by_me_count"], 3)

            # Re-import same export to verify deduplication
            res_dup = ChatImporter.parse_and_store_whatsapp_text(
                synthetic_chat, contact_id=cid, my_name_hint="Jordan"
            )
            self.assertEqual(res_dup["inserted"], 0)
            self.assertEqual(res_dup["duplicates_skipped"], 5)
        finally:
            delete_contact(cid)

    def test_import_whatsapp_zip_bytes(self):
        c = create_contact("Zip Partner", platform="whatsapp", relationship="friend")
        cid = c["id"]
        try:
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr(
                    "_chat.txt",
                    "29/11/25, 10:15 pm - Zip Partner: Kal milte hai?\n"
                    "29/11/25, 10:16 pm - Jordan: Haan 5 baje done\n",
                )
            res = ChatImporter.import_file_bytes(
                "chat.zip", buf.getvalue(), contact_id=cid, my_name_hint="Jordan"
            )
            self.assertTrue(res["success"])
            self.assertEqual(res["inserted"], 2)
            self.assertEqual(res["sent_by_me_count"], 1)
        finally:
            delete_contact(cid)

    def test_parse_instagram_json_and_html(self):
        c = create_contact("Sam Bro", platform="instagram", relationship="best_friend")
        cid = c["id"]
        try:
            # Mojibake emoji test
            emoji_latin1 = "🔥".encode("utf-8").decode("latin1")
            synthetic_insta = {
                "messages": [
                    {
                        "sender_name": "Jordan",
                        "content": f"bro scene set hai {emoji_latin1}",
                        "timestamp_ms": 1700000005000,
                    },
                    {
                        "sender_name": "Sam Bro",
                        "content": "bhai call pe aa jaldi",
                        "timestamp_ms": 1700000000000,
                    },
                ]
            }
            with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
                json.dump(synthetic_insta, f)
                temp_path = f.name

            try:
                res = ChatImporter.import_instagram_json(
                    temp_path, contact_id=cid, my_name_hint="Jordan"
                )
                self.assertTrue(res["success"])
                self.assertEqual(res["inserted"], 2)
                conn = get_db_connection()
                row = conn.execute(
                    "SELECT text FROM imported_messages WHERE contact_id = ? AND is_from_me = 1",
                    (cid,),
                ).fetchone()
                conn.close()
                self.assertIn("🔥", row["text"])
            finally:
                os.unlink(temp_path)

            html_sample = """
            <div class="pam">
              <div class="_2ph_ _a6-h">Sam Bro</div>
              <div class="_2ph_ _a6-p">kaha gaya?</div>
              <div class="_3-94 _a6-o">Dec 01, 2025, 9:00 PM</div>
            </div>
            """
            res_html = ChatImporter.parse_and_store_instagram_html(
                html_sample, contact_id=cid, my_name_hint="Jordan"
            )
            self.assertTrue(res_html["success"])
            self.assertEqual(res_html["inserted"], 1)
        finally:
            delete_contact(cid)


if __name__ == "__main__":
    unittest.main()

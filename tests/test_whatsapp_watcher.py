"""
WhatsApp Watcher & Sequential Bubble Queue Tests
Uses a patched clipboard helper and isolated watcher instance — zero real DB or clipboard side effects.
"""
import sqlite3
import time
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.core.whatsapp_watcher import WhatsAppLocalWatcher


class TestBubbleQueue(unittest.TestCase):
    def setUp(self):
        self.copied = []
        self.watcher = WhatsAppLocalWatcher()

    def test_multi_bubble_queue_and_completion(self):
        draft = "Hey\nChecking right now\nGive me 2 mins"
        with patch("app.core.whatsapp_watcher.security_controller.copy_to_clipboard", side_effect=lambda t: self.copied.append(t) or True), \
             patch.object(self.watcher, "_play_sound"), \
             patch.object(self.watcher, "get_session_max_pk", return_value=500):
            state = self.watcher.arm_queue(session_id=12, contact_id=1, contact_name="Alex", draft_text=draft)
            self.assertTrue(state["active"])
            self.assertEqual(state["index"], 0)
            self.assertEqual(state["total"], 3)
            self.assertEqual(self.copied, ["Hey"])

            # Simulate Enter/send 1 detected via read-only WhatsApp WAL
            s2 = self.watcher.advance_queue(source="db", sent_pk=501, sent_text="Hey")
            self.assertTrue(s2["active"])
            self.assertEqual(s2["index"], 1)
            self.assertEqual(self.copied[-1], "Checking right now")

            # Simulate Enter/send 2
            s3 = self.watcher.advance_queue(source="db", sent_pk=502, sent_text="Checking right now")
            self.assertTrue(s3["active"])
            self.assertEqual(s3["index"], 2)
            self.assertEqual(self.copied[-1], "Give me 2 mins")

            # Simulate final Enter/send 3 -> queue completes cleanly
            done = self.watcher.advance_queue(source="db", sent_pk=503, sent_text="Give me 2 mins")
            self.assertFalse(done["active"])
            self.assertTrue(done.get("completed"))

    def test_manual_hotkey_anti_double_skip_guard(self):
        draft = "First line\nSecond line\nThird line"
        with patch("app.core.whatsapp_watcher.security_controller.copy_to_clipboard", side_effect=lambda t: self.copied.append(t) or True), \
             patch.object(self.watcher, "_play_sound"), \
             patch.object(self.watcher, "get_session_max_pk", return_value=100):
            self.watcher.arm_queue(session_id=9, contact_id=2, contact_name="Sam", draft_text=draft)

            # User hits Option+N right as First line is sent, before DB commit arrives
            s_manual = self.watcher.advance_queue(source="manual")
            self.assertEqual(s_manual["index"], 1)
            self.assertEqual(self.copied[-1], "Second line")

            # Late DB flush of "First line" must NOT skip "Second line"
            s_echo = self.watcher.advance_queue(source="db", sent_pk=101, sent_text="First line")
            self.assertEqual(s_echo["index"], 1)
            self.assertEqual(s_echo["current_bubble"], "Second line")

            # Sending "Second line" normally advances cleanly to "Third line"
            s_next = self.watcher.advance_queue(source="db", sent_pk=102, sent_text="Second line")
            self.assertEqual(s_next["index"], 2)
            self.assertEqual(self.copied[-1], "Third line")

    def test_single_bubble_does_not_leave_queue_active(self):
        with patch("app.core.whatsapp_watcher.security_controller.copy_to_clipboard", side_effect=lambda t: self.copied.append(t) or True):
            state = self.watcher.arm_queue(session_id=9, contact_id=2, contact_name="Sam", draft_text="Single line reply")
            self.assertFalse(state["active"])
            self.assertTrue(state.get("single"))
            self.assertEqual(self.copied, ["Single line reply"])

    def test_diagnose_access_reports_permission_denied(self):
        with patch("app.core.whatsapp_watcher.sys.platform", "darwin"), \
             patch("app.core.whatsapp_watcher.WHATSAPP_CONTAINER_DIR") as mock_dir, \
             patch("app.core.whatsapp_watcher.os.listdir", side_effect=PermissionError("Operation not permitted")):
            mock_dir.exists.return_value = True
            diag = self.watcher.diagnose_access()
            self.assertFalse(diag["available"])
            self.assertEqual(diag["reason"], "permission_denied")

        with patch("app.core.whatsapp_watcher.sys.platform", "darwin"), \
             patch("app.core.whatsapp_watcher.WHATSAPP_CONTAINER_DIR") as mock_dir, \
             patch("app.core.whatsapp_watcher.os.listdir", return_value=["ChatStorage.sqlite"]), \
             patch("app.core.whatsapp_watcher.WHATSAPP_DB_PATH") as mock_db, \
             patch.object(self.watcher, "get_read_only_connection", side_effect=sqlite3.OperationalError("unable to open database file")):
            mock_dir.exists.return_value = True
            mock_db.exists.return_value = True
            diag = self.watcher.diagnose_access()
            self.assertFalse(diag["available"])
            self.assertEqual(diag["reason"], "permission_denied")


if __name__ == "__main__":
    unittest.main()

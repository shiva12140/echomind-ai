"""
EchoMind AI Lightweight Local Web Server & API
Built with Python standard library http.server (ThreadingHTTPServer).
Ultra-low memory (~25MB RAM), zero third-party dependencies, localhost only.
"""
import os
import json
import base64
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

from app.core.config import SERVER_HOST, SERVER_PORT
from app.core.database import (
    list_contacts,
    get_contact_by_id,
    create_contact,
    update_contact,
    delete_contact,
    get_db_connection,
    get_user_settings,
    update_user_settings,
)
from app.core.security import security_controller
from app.core.reply_generator import ReplyGenerator
from app.core.importer import ChatImporter
from app.core.style_engine import StyleEngine
from app.core.memory import MemoryEngine
from app.core.reports import DailyReporter
from app.core.intelligence import AntigravityIntelligenceBridge
from app.core.whatsapp_watcher import whatsapp_watcher

STATIC_DIR = Path(__file__).parent / "static"


class ReusableThreadingHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True


class EchoMindRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def send_json(self, data: dict, status_code: int = 200):
        body = json.dumps(data).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def read_json_body(self) -> dict:
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length > 0:
                raw = self.rfile.read(content_length).decode("utf-8")
                return json.loads(raw)
        except Exception:
            pass
        return {}

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/api/status":
            conn = get_db_connection()
            draft_count = conn.execute("SELECT COUNT(*) as c FROM drafts WHERE status = 'pending'").fetchone()["c"]
            contact_count = conn.execute("SELECT COUNT(*) as c FROM contacts WHERE allow_analysis = 1").fetchone()["c"]
            conn.close()
            settings = get_user_settings()
            ag_status = AntigravityIntelligenceBridge.check_connection()
            wa_diag = whatsapp_watcher.diagnose_access()

            self.send_json({
                "status": "operational" if security_controller.is_operational else "stopped",
                "emergency_stop": security_controller._emergency_stop,
                "paused": security_controller._paused,
                "ai_engine": "Google Antigravity Cloud (Gemini)",
                "antigravity_connected": ag_status.get("connected", False),
                "antigravity_reason": ag_status.get("reason", ""),
                "local_llm_installed": False,
                "zero_send_enforced": True,
                "whatsapp_db_available": wa_diag.get("available", False),
                "whatsapp_reason": wa_diag.get("reason", "unknown"),
                "whatsapp_message": wa_diag.get("message", ""),
                "monitored_sessions_count": len(whatsapp_watcher._monitored_sessions),
                "owner_name": settings.get("owner_name", "Me"),
                "pending_drafts": draft_count,
                "active_contacts": contact_count,
                "port": SERVER_PORT,
            })
            return

        elif path == "/api/settings":
            self.send_json({"settings": get_user_settings()})
            return

        elif path == "/api/whatsapp/chats":
            wa_diag = whatsapp_watcher.diagnose_access()
            chats = whatsapp_watcher.list_available_chats(limit=60) if wa_diag.get("available") else []
            self.send_json({
                "available": wa_diag.get("available", False),
                "reason": wa_diag.get("reason", "unknown"),
                "message": wa_diag.get("message", ""),
                "chats": chats,
            })
            return

        elif path == "/api/contacts":
            self.send_json({"contacts": list_contacts()})
            return

        elif path == "/api/queue":
            self.send_json(whatsapp_watcher.get_queue_status())
            return

        elif path == "/api/drafts":
            conn = get_db_connection()
            rows = conn.execute(
                """
                SELECT d.id, d.contact_id, c.display_name, d.platform, d.incoming_text,
                       d.recommended_draft, d.alternative_drafts_json, d.tone, d.status, d.created_at
                FROM drafts d
                JOIN contacts c ON d.contact_id = c.id
                ORDER BY d.id DESC
                LIMIT 30
                """
            ).fetchall()
            drafts = []
            for r in rows:
                item = dict(r)
                item["alternatives"] = json.loads(item["alternative_drafts_json"] or "[]")
                drafts.append(item)
            conn.close()
            self.send_json({"drafts": drafts})
            return

        elif path == "/api/reports/daily":
            report = DailyReporter.generate_daily_report()
            self.send_json({"report": report})
            return

        elif path.startswith("/api/style/"):
            try:
                cid = int(path.split("/")[-1])
                profile = StyleEngine.get_style_profile(cid)
                self.send_json({"profile": profile})
            except Exception as e:
                self.send_json({"error": str(e)}, status_code=400)
            return

        elif path.startswith("/api/memories/"):
            try:
                cid = int(path.split("/")[-1])
                memories = MemoryEngine.get_contact_memories(cid)
                self.send_json({"memories": memories})
            except Exception as e:
                self.send_json({"error": str(e)}, status_code=400)
            return

        # Serve static frontend files
        if path == "/" or path == "/index.html":
            file_path = STATIC_DIR / "index.html"
            content_type = "text/html"
        elif path.endswith(".js"):
            file_path = STATIC_DIR / path.lstrip("/")
            content_type = "application/javascript"
        elif path.endswith(".css"):
            file_path = STATIC_DIR / path.lstrip("/")
            content_type = "text/css"
        else:
            file_path = STATIC_DIR / "index.html"
            content_type = "text/html"

        if file_path.exists():
            with open(file_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_error(404, "File Not Found")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self.read_json_body()

        if path == "/api/settings":
            updated = update_user_settings(body)
            self.send_json({"success": True, "settings": updated})
            return

        elif path == "/api/contacts/create":
            display_name = (body.get("display_name") or "").strip()
            if not display_name:
                self.send_json({"success": False, "error": "display_name is required."}, status_code=400)
                return
            try:
                contact = create_contact(
                    display_name=display_name,
                    platform=body.get("platform", "whatsapp"),
                    relationship=body.get("relationship", "friend"),
                    preferred_language=body.get("preferred_language", "hinglish"),
                    tone=body.get("tone", "natural"),
                    notes=body.get("notes", ""),
                    allow_analysis=body.get("allow_analysis", True),
                    whatsapp_partner_name=body.get("whatsapp_partner_name", ""),
                )
                whatsapp_watcher.discover_monitored_sessions()
                self.send_json({"success": True, "contact": contact})
            except Exception as e:
                self.send_json({"success": False, "error": str(e)}, status_code=400)
            return

        elif path == "/api/contacts/update":
            contact_id = body.get("contact_id")
            if not contact_id:
                self.send_json({"success": False, "error": "contact_id required."}, status_code=400)
                return
            updated = update_contact(int(contact_id), body)
            whatsapp_watcher.discover_monitored_sessions()
            self.send_json({"success": True, "contact": updated})
            return

        elif path == "/api/contacts/delete":
            contact_id = body.get("contact_id")
            if not contact_id:
                self.send_json({"success": False, "error": "contact_id required."}, status_code=400)
                return
            ok = delete_contact(int(contact_id))
            whatsapp_watcher.discover_monitored_sessions()
            self.send_json({"success": ok})
            return

        elif path == "/api/contacts/calibrate":
            contact_id = body.get("contact_id")
            if not contact_id:
                self.send_json({"success": False, "error": "contact_id required."}, status_code=400)
                return
            res = StyleEngine.calibrate_persona_with_ai(int(contact_id))
            self.send_json(res)
            return

        elif path == "/api/memories/add":
            contact_id = body.get("contact_id")
            content = (body.get("content") or "").strip()
            category = (body.get("category") or "fact").strip()
            if not contact_id or not content:
                self.send_json({"success": False, "error": "contact_id and content required."}, status_code=400)
                return
            mem_id = MemoryEngine.add_memory(int(contact_id), category, content)
            self.send_json({"success": True, "id": mem_id})
            return

        elif path == "/api/memories/delete":
            memory_id = body.get("memory_id")
            if not memory_id:
                self.send_json({"success": False, "error": "memory_id required."}, status_code=400)
                return
            ok = MemoryEngine.delete_memory(int(memory_id))
            self.send_json({"success": ok})
            return

        elif path == "/api/drafts/generate":
            contact_id = body.get("contact_id")
            incoming_text = (body.get("incoming_text") or "").strip()
            tone = body.get("tone", "natural")
            custom_instruction = body.get("custom_instruction", "")

            if not contact_id or not incoming_text:
                self.send_json({"success": False, "error": "Missing contact_id or incoming_text."}, status_code=400)
                return

            result = ReplyGenerator.generate_reply(int(contact_id), incoming_text, tone, custom_instruction)
            if result.get("success") and body.get("queue"):
                cid_int = int(contact_id)
                sid = whatsapp_watcher.get_session_for_contact(cid_int)
                q_state = whatsapp_watcher.arm_queue(
                    sid,
                    cid_int,
                    result.get("contact_name", "Contact"),
                    result.get("recommended_draft", ""),
                )
                result["queue"] = q_state
            self.send_json(result)
            return

        elif path == "/api/drafts/copy":
            text = body.get("text", "")
            if body.get("queue"):
                cid_int = int(body.get("contact_id") or 0)
                sid = int(body.get("session_id") or 0) or (
                    whatsapp_watcher.get_session_for_contact(cid_int) if cid_int else 0
                )
                c = get_contact_by_id(cid_int) if cid_int else None
                cname = c["display_name"] if c else "Contact"
                q_state = whatsapp_watcher.arm_queue(sid, cid_int, cname, text)
                msg = (
                    "Bubble 1 copied — next bubbles auto-load on send."
                    if q_state.get("active")
                    else "Draft copied to clipboard."
                )
                self.send_json({"success": bool(q_state.get("current_bubble")), "message": msg, "queue": q_state})
                return
            success = security_controller.copy_to_clipboard(text)
            self.send_json({"success": success, "message": "Draft copied to clipboard." if success else "Copy failed."})
            return

        elif path == "/api/queue/arm":
            text = body.get("text", "")
            cid_int = int(body.get("contact_id") or 0)
            sid = int(body.get("session_id") or 0) or (
                whatsapp_watcher.get_session_for_contact(cid_int) if cid_int else 0
            )
            c = get_contact_by_id(cid_int) if cid_int else None
            cname = body.get("contact_name") or (c["display_name"] if c else "Contact")
            q_state = whatsapp_watcher.arm_queue(sid, cid_int, cname, text)
            self.send_json({"success": bool(q_state.get("current_bubble")), "queue": q_state})
            return

        elif path == "/api/queue/next":
            q_state = whatsapp_watcher.advance_queue(source="manual")
            self.send_json({"success": True, "queue": q_state})
            return

        elif path == "/api/queue/clear":
            q_state = whatsapp_watcher.clear_queue()
            self.send_json({"success": True, "queue": q_state})
            return

        elif path == "/api/drafts/insert":
            text = body.get("text", "")
            platform = body.get("platform", "whatsapp")
            result = security_controller.safe_insert_draft(text, platform)
            self.send_json(result)
            return

        elif path == "/api/drafts/action":
            draft_id = body.get("draft_id")
            action = body.get("action")  # discarded, approved_example, copied
            if draft_id and action:
                conn = get_db_connection()
                row = conn.execute(
                    "SELECT contact_id, incoming_text, recommended_draft FROM drafts WHERE id = ?",
                    (draft_id,),
                ).fetchone()
                conn.execute("UPDATE drafts SET status = ? WHERE id = ?", (action, draft_id))
                conn.commit()
                conn.close()
                if action == "approved_example" and row:
                    MemoryEngine.save_approved_example(
                        row["contact_id"], row["incoming_text"], row["recommended_draft"]
                    )
                self.send_json({"success": True})
            else:
                self.send_json({"success": False, "error": "Invalid params"}, status_code=400)
            return

        elif path == "/api/emergency_stop":
            security_controller.emergency_stop("Triggered from UI/Menu bar")
            self.send_json({"success": True, "status": "stopped"})
            return

        elif path == "/api/resume":
            security_controller.resume()
            self.send_json({"success": True, "status": "operational"})
            return

        elif path in ("/api/import/whatsapp", "/api/import/chat"):
            contact_id = body.get("contact_id")
            chat_text = body.get("chat_text", "")
            file_path = (body.get("file_path") or "").strip()
            file_name = (body.get("file_name") or "").strip()
            file_base64 = body.get("file_base64", "")
            my_name_hint = body.get("my_name_hint")
            run_ai_calibration = bool(body.get("calibrate_ai", True))

            if not contact_id:
                self.send_json({"success": False, "error": "Missing contact_id"}, status_code=400)
                return

            cid = int(contact_id)
            if file_base64 and file_name:
                try:
                    raw_bytes = base64.b64decode(file_base64)
                    res = ChatImporter.import_file_bytes(file_name, raw_bytes, cid, my_name_hint)
                except Exception as e:
                    res = {"success": False, "error": f"Failed to decode uploaded file: {e}"}
            elif file_path and os.path.exists(os.path.expanduser(file_path)):
                res = ChatImporter.import_whatsapp_file(os.path.expanduser(file_path), cid, my_name_hint)
            elif chat_text.strip():
                res = ChatImporter.parse_and_store_whatsapp_text(chat_text, cid, my_name_hint)
            else:
                res = {"success": False, "error": "Choose a file (.zip/.txt/.json/.html) or paste chat text."}

            if res.get("success"):
                if run_ai_calibration:
                    cal = StyleEngine.calibrate_persona_with_ai(cid)
                    res["style_profile"] = cal.get("profile")
                    res["ai_style_dna"] = cal.get("ai_style_dna")
                else:
                    res["style_profile"] = StyleEngine.build_profile_for_contact(cid)

            self.send_json(res)
            return

        self.send_error(404, "Endpoint Not Found")


def run_server():
    server_address = (SERVER_HOST, SERVER_PORT)
    httpd = ReusableThreadingHTTPServer(server_address, EchoMindRequestHandler)
    print(f"EchoMind AI Server running at http://{SERVER_HOST}:{SERVER_PORT}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        httpd.server_close()

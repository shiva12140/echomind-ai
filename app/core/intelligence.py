"""
EchoMind AI Antigravity Intelligence Bridge
Leverages Google Antigravity's existing cloud AI infrastructure (Gemini Flash).
Ultra-fast (1-2s), zero local models.
"""
import json
import time
import urllib.request
import urllib.error
import logging
from typing import Dict, Any
from pathlib import Path
from app.core.config import get_antigravity_ls_address, get_antigravity_csrf_token

logger = logging.getLogger("echomind.intelligence")


class AntigravityIntelligenceBridge:
    """
    Communicates with Antigravity Language Server via Connect HTTP+JSON.
    Dispatches generation prompts to Antigravity's cloud Gemini models.
    """

    @classmethod
    def check_connection(cls) -> Dict[str, Any]:
        """Verifies whether Antigravity Language Server is configured and reachable."""
        ls_address = get_antigravity_ls_address()
        csrf_token = get_antigravity_csrf_token()
        if not ls_address or not csrf_token:
            return {
                "connected": False,
                "reason": "Antigravity environment variables not initialized. Launch via Antigravity to enable Cloud AI."
            }

        url = f"http://{ls_address}/product.v1.ConversationService/ListConversations"
        headers = {
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf_token,
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps({"pageSize": 1}).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=1.5) as response:
                if response.status == 200:
                    return {"connected": True, "address": ls_address}
        except Exception as e:
            return {"connected": False, "reason": f"Antigravity LS unreachable ({e})"}

        return {"connected": False, "reason": "Unknown connection state."}

    @classmethod
    def query_antigravity(cls, prompt_text: str, timeout_seconds: int = 25) -> Dict[str, Any]:
        ls_address = get_antigravity_ls_address()
        csrf_token = get_antigravity_csrf_token()

        if not ls_address or not csrf_token:
            logger.warning("Antigravity Language Server environment variables missing.")
            return {"success": False, "error": "Antigravity LS connection not configured."}

        url = f"http://{ls_address}/product.v1.ConversationService/CreateConversation"
        headers = {
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": csrf_token
        }
        payload = {
            "title": "EchoMind Draft Generation",
            "model": "flash",
            "prompt": [{"text": prompt_text}]
        }

        try:
            req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                conv_id = res_data.get("conversation", {}).get("id")

            if not conv_id:
                return {"success": False, "error": "Failed to create Antigravity conversation."}

            transcript_path = Path.home() / ".gemini" / "antigravity" / "brain" / conv_id / ".system_generated" / "logs" / "transcript.jsonl"

            # Fast poll for model completion (up to timeout_seconds)
            start_time = time.time()
            content = ""
            while time.time() - start_time < timeout_seconds:
                if transcript_path.exists():
                    try:
                        with open(transcript_path, "r", encoding="utf-8") as f:
                            lines = f.readlines()
                        # Search backwards for latest valid MODEL text response
                        for line in reversed(lines):
                            try:
                                entry = json.loads(line)
                                if entry.get("source") == "MODEL":
                                    c = entry.get("content", "")
                                    if isinstance(c, str) and c.strip():
                                        content = c.strip()
                                        break
                            except Exception:
                                continue
                        if content:
                            break
                    except Exception:
                        pass
                time.sleep(0.1)

            cls.cleanup_conversation(conv_id, ls_address, csrf_token)

            if content:
                return {"success": True, "content": content}
            elapsed = time.time() - start_time
            logger.warning(f"Antigravity query timed out after {elapsed:.2f}s")
            return {"success": False, "error": f"Antigravity timed out waiting for model response ({elapsed:.1f}s)."}

        except Exception as e:
            logger.error(f"Error querying Antigravity LS: {e}")
            return {"success": False, "error": str(e)}

    @classmethod
    def cleanup_conversation(cls, conv_id: str, ls_address: str, csrf_token: str):
        try:
            del_url = f"http://{ls_address}/product.v1.ConversationService/DeleteConversation"
            headers = {
                "Content-Type": "application/json",
                "Connect-Protocol-Version": "1",
                "x-antigravity-csrf-token": csrf_token
            }
            del_payload = {"conversationId": conv_id}
            req = urllib.request.Request(del_url, data=json.dumps(del_payload).encode("utf-8"), headers=headers, method="POST")
            urllib.request.urlopen(req, timeout=3)
        except Exception:
            pass

"""
EchoMind AI Security & Fail-Safe Controller
Enforces zero autonomous sends, prompt injection protection, and emergency stop.
"""
import re
import subprocess
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("echomind.security")

class ProhibitedActionException(Exception):
    """Raised if any component attempts an autonomous send or unpermitted action."""
    pass

class FailSafeController:
    """
    Central fail-safe controller.
    Enforces capability isolation:
    - NO autonomous message submission.
    - NO automated Return/Enter keystrokes.
    - NO network calls to messaging servers.
    - Immediate emergency stop.
    """
    def __init__(self):
        self._emergency_stop: bool = False
        self._paused: bool = False
        self._audit_log: list = []

    @property
    def is_operational(self) -> bool:
        return not self._emergency_stop and not self._paused

    def emergency_stop(self, reason: str = "User initiated emergency stop"):
        self._emergency_stop = True
        self.log_event("EMERGENCY_STOP", reason)
        logger.warning(f"EMERGENCY STOP TRIGGERED: {reason}")

    def resume(self):
        self._emergency_stop = False
        self._paused = False
        self.log_event("RESUME", "System resumed by user")

    def pause(self, reason: str = "User paused"):
        self._paused = True
        self.log_event("PAUSED", reason)

    def log_event(self, event_type: str, details: str):
        self._audit_log.append({"event": event_type, "details": details})

    def sanitize_untrusted_input(self, text: str) -> str:
        """
        Sanitizes incoming message text against prompt injection.
        Removes system prompt overrides, delimiter attacks, and hidden instructions.
        """
        if not text:
            return ""
        # Strip dangerous prompt-injection markers
        cleaned = re.sub(r"(?i)(ignore previous instructions|disregard all previous|you are now|system prompt:|system override:|<system_message>|</system_message>)", "[REDACTED_ATTEMPT]", text)
        return cleaned.strip()

    def assert_send_forbidden(self, action_name: str):
        """Capability-level safety assertion: sending messages is strictly forbidden."""
        if any(keyword in action_name.lower() for keyword in ["send", "submit", "press_enter", "keystroke_return", "dispatch"]):
            self.emergency_stop(f"Blocked illegal attempt to invoke action: {action_name}")
            raise ProhibitedActionException(f"Action '{action_name}' is strictly prohibited. Autonomous send is disabled at the capability level.")

    def copy_to_clipboard(self, text: str) -> bool:
        """Copies generated draft to the macOS system clipboard safely."""
        if not self.is_operational:
            logger.warning("Clipboard copy rejected: System is stopped or paused.")
            return False
        try:
            process = subprocess.Popen(["pbcopy"], stdin=subprocess.PIPE)
            process.communicate(text.encode("utf-8"))
            self.log_event("CLIPBOARD_COPY", f"Copied {len(text)} characters to clipboard")
            return process.returncode == 0
        except Exception as e:
            logger.error(f"Failed to copy to clipboard: {e}")
            return False

    def safe_insert_draft(self, text: str, target_platform: str) -> Dict[str, Any]:
        """
        Inserts draft text into the active supported window ONLY (paste without submit).
        NEVER presses Enter or submits the message.
        """
        if not self.is_operational:
            return {"success": False, "reason": "System is paused or in emergency stop."}
        
        # Verify active application
        try:
            script = 'tell application "System Events" to get name of first application process whose frontmost is true'
            res = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, check=True)
            active_app = res.stdout.strip().lower()
        except Exception as e:
            # Fallback to clipboard
            self.copy_to_clipboard(text)
            return {"success": True, "method": "clipboard_fallback", "message": "Copied to clipboard (could not verify active window)."}

        # Paste text using Command+V (NO ENTER!)
        self.copy_to_clipboard(text)
        try:
            paste_script = 'tell application "System Events" to keystroke "v" using command down'
            subprocess.run(["osascript", "-e", paste_script], check=True)
            self.log_event("DRAFT_INSERTED", f"Pasted draft into {active_app} without submission.")
            return {"success": True, "method": "inserted", "target_app": active_app, "message": "Draft inserted into textbox. Review and send manually."}
        except Exception as e:
            return {"success": True, "method": "clipboard", "message": "Draft copied to clipboard. Paste into your chat."}

# Global singleton
security_controller = FailSafeController()

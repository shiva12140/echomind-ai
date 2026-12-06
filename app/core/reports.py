"""
EchoMind AI Daily Intelligence Reporting Engine
Summarizes conversations analyzed, pending replies, unanswered questions, and style updates.
"""
import json
from datetime import datetime, date
from typing import Dict, Any
from app.core.database import get_db_connection

class DailyReporter:
    """Compiles daily communication summaries and pending action items."""

    @classmethod
    def generate_daily_report(cls, target_date: str = None) -> Dict[str, Any]:
        if not target_date:
            target_date = date.today().isoformat()

        conn = get_db_connection()

        # 1. Total messages analyzed today
        msg_count = conn.execute("""
            SELECT COUNT(*) as count FROM imported_messages
            WHERE date(created_at) = date(?)
        """, (target_date,)).fetchone()["count"]

        # 2. Pending drafts needing review
        draft_rows = conn.execute("""
            SELECT d.id, c.display_name, d.platform, d.incoming_text, d.recommended_draft, d.created_at
            FROM drafts d
            JOIN contacts c ON d.contact_id = c.id
            WHERE d.status = 'pending'
            ORDER BY d.id DESC
        """).fetchall()
        pending_drafts = [dict(r) for r in draft_rows]

        # 3. Active contacts breakdown
        contacts = conn.execute("SELECT id, display_name, platform, relationship FROM contacts WHERE allow_analysis = 1").fetchall()

        # 4. Compile Report
        report_data = {
            "date": target_date,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "messages_analyzed_today": msg_count,
            "monitored_contacts_count": len(contacts),
            "pending_drafts_count": len(pending_drafts),
            "pending_drafts": pending_drafts[:5],
            "key_summary": f"Monitoring {len(contacts)} prioritized contacts. {len(pending_drafts)} replies prepared for manual review.",
            "unanswered_questions_detected": [
                {"contact": d["display_name"], "question": d["incoming_text"][:80]}
                for d in pending_drafts if "?" in d["incoming_text"]
            ]
        }

        # Store in daily_reports table
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO daily_reports (report_date, content_json)
            VALUES (?, ?)
            ON CONFLICT(report_date) DO UPDATE SET
                content_json = excluded.content_json,
                created_at = CURRENT_TIMESTAMP
        """, (target_date, json.dumps(report_data)))
        conn.commit()
        conn.close()

        return report_data

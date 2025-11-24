# app/services/ai_summary_bg.py
from datetime import datetime, timezone
import json
import logging
from sqlmodel import select
from app.database.postgres import db_session
from app.models.archive_html_model import  ArchiveHTML
from app.utils.natural_language_diff import natural_language_summary
from app.models.diff_history import DiffHistory  # your existing function

log = logging.getLogger(__name__)

def compute_ai_summary_for_diff(old_id: int, new_id: int) -> None:
    """
    Background job. Computes AI summary for (old_id,new_id) and persists it
    onto the latest DiffHistory row. Safe to call multiple times (idempotent).
    """
    with db_session() as session:
        rec = session.exec(
            select(DiffHistory)
            .where(DiffHistory.old_id == old_id, DiffHistory.new_id == new_id)
            .order_by(DiffHistory.timestamp.desc())
            .limit(1)
        ).first()

        if not rec:
            log.warning("No DiffHistory row for (%s,%s). Skipping.", old_id, new_id)
            return

        # Don’t recompute if already done
        if rec.final_report:
            log.info("AI summary already present for (%s,%s).", old_id, new_id)
            return

        old_entry = session.exec(select(ArchiveHTML).where(ArchiveHTML.id == int(old_id))).first()
        new_entry = session.exec(select(ArchiveHTML).where(ArchiveHTML.id == int(new_id))).first()
        if not old_entry or not new_entry:
            log.error("Missing ArchiveHTML rows for (%s,%s).", old_id, new_id)
            return

        if not getattr(old_entry, "html_file", None) or not getattr(new_entry, "html_file", None):
            log.error("Missing html_file on ArchiveHTML rows for (%s,%s).", old_id, new_id)
            return

        try:
            result = natural_language_summary(old_entry.html_file, new_entry.html_file) or {}
            raw = result.get("raw_diffs", [])
            rec.final_report = result.get("final_report")
            rec.raw_diffs = json.dumps(raw, ensure_ascii=False)
            rec.summary_saved_at = datetime.now(timezone.utc)
            session.add(rec)
            session.commit()
            log.info("AI summary saved for (%s,%s).", old_id, new_id)
        except Exception:
            log.exception("AI summary failed for (%s,%s).", old_id, new_id)
            session.rollback()

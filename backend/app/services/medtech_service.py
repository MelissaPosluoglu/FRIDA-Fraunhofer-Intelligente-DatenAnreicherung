# backend/app/services/medtech_service.py
from __future__ import annotations

import base64
import mimetypes
from typing import List, Dict, Iterable, Optional
from itertools import groupby
from datetime import datetime

from sqlmodel import select
from app.database.postgres import db_session  # <- use your real session helpers
from app.models.archive_html_model import ArchiveHTML
from app.utils.natural_language_diff import natural_language_summary
from app.database.minio import get_minio_client
from app.models.diff_history import DiffHistory

class NotFoundError(Exception):
    """Raised when requested versions/HTML cannot be found."""
    pass


def _to_iso(dt_or_str) -> str:
    """
    Normalize various timestamp fields to ISO 8601 string.
    - Prefer datetime (e.g., scraped_at, created_at).
    - Fallback: parse legacy string like 'YYYYMMDDHHMMSS'.
    - If everything fails, return current UTC time.
    """
    if isinstance(dt_or_str, datetime):
        return dt_or_str.isoformat()

    if isinstance(dt_or_str, str) and dt_or_str:
        # try typical compact format 'YYYYMMDDHHMMSS'
        try:
            if len(dt_or_str) == 14 and dt_or_str.isdigit():
                dt = datetime.strptime(dt_or_str, "%Y%m%d%H%M%S")
                return dt.isoformat()
            # try a generic parse attempt
            try:
                # Python 3.11+ fromisoformat might work if the string is ISO-like
                return datetime.fromisoformat(dt_or_str).isoformat()
            except Exception:
                pass
        except Exception:
            pass
    
    # Last resort
    return datetime.utcnow().isoformat()


def _rows_for_grouping(entries: Iterable[ArchiveHTML]) -> List[Dict]:
    """
    Convert ArchiveHTML rows into simple dicts usable for grouping/serialization.
    Uses scraped_at if present, else timestamp (legacy string), else now.
    """
    rows: List[Dict] = []
    for e in entries:
        # Only consider rows with URL and HTML present for the medtech diff use case
        if not getattr(e, "url", None):
            continue
        # prefer 'scraped_at' (datetime); otherwise fallback to 'timestamp' (string)
        ts = getattr(e, "scraped_at", None)
        if not ts:
            ts = getattr(e, "timestamp", None)  # may be string like 'YYYYMMDDHHMMSS'
        rows.append(
            {
                "id": e.id,
                "url": e.url,
                "timestamp": _to_iso(ts),
            }
        )
    return rows


def get_all_urls() -> List[Dict]:
    """
    Retrieves all unique URLs and their associated scraping runs from the database,
    then groups them by URL.

    Returns:
        [
            {
                "url": "...",
                "last_scrape": "2025-09-05T12:34:56.000000",
                "runs": [{"id": 1, "timestamp": "..."}, ...]
            },
            ...
        ]
    """
    # Load all entries in one go; Python handles legacy-field normalization
    with db_session() as session:
        entries = session.exec(select(ArchiveHTML)).all()

    rows = _rows_for_grouping(entries)

    result: List[Dict] = []
    # groupby needs data sorted by the key
    sorted_rows = sorted(rows, key=lambda r: (r["url"], r["timestamp"]))
    for url, group_iter in groupby(sorted_rows, key=lambda r: r["url"]):
        group_list = list(group_iter)
        # Sort runs by timestamp ascending for consistent last_scrape
        runs = sorted(
            [{"id": r["id"], "timestamp": r["timestamp"]} for r in group_list],
            key=lambda r: r["timestamp"],
        )
        if runs:
            result.append(
                {
                    "url": url,
                    "last_scrape": runs[-1]["timestamp"],
                    "runs": runs,
                }
            )
    return result


def _screenshot_data_url(obj_name: Optional[str]) -> Optional[str]:
    """Return a data: URL for the screenshot object, or pass through http(s) URLs, or None."""
    if not obj_name:
        return None
    if isinstance(obj_name, str) and obj_name.startswith(("http://", "https://", "data:")):
        return obj_name  # already a URL/data-URL
    bucket =  "webscraper-screenshots"
    mc = get_minio_client()
    try:
        # Download object bytes from MinIO
        obj = mc.get_object(bucket, obj_name)
        data = obj.read()
    finally:
        # Ensure connection is released back to the pool
        try:
            obj.close(); obj.release_conn()
        except Exception:
            pass

    # Guess MIME type by filename; default to PNG     
    mime = mimetypes.guess_type(obj_name)[0] or "image/png"
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


# service
def compare_versions(url: str, oldId: str, newId: str) -> dict:
    old_id, new_id = int(oldId), int(newId)
    with db_session() as s:
        old_entry = s.get(ArchiveHTML, old_id)
        new_entry = s.get(ArchiveHTML, new_id)
    if not old_entry or not new_entry or not old_entry.html_file or not new_entry.html_file:
        raise NotFoundError("Missing HTML")

    result = {
        "chunks": [{
            "id": "1",
            "htmlDiff": (
                "<h3>AI-based Analysis</h3>"
                "<p>Summary is being prepared in the background…</p>"
            ),
        }],
        "oldScreenshot": _screenshot_data_url(getattr(old_entry, "screenshot", None)),
        "newScreenshot": _screenshot_data_url(getattr(new_entry, "screenshot", None)),
    }

    with db_session(commit=True) as s:
        s.add(DiffHistory(url=url, old_id=old_id, new_id=new_id,label= new_entry.label, report=result))
    return result

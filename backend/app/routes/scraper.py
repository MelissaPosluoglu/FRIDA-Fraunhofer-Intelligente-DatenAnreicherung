from typing import List, Optional
from datetime import datetime
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, Query, HTTPException
from fastapi import APIRouter, BackgroundTasks, Depends, Query, HTTPException
from sqlmodel import Session, select
from sqlalchemy import desc

from app.database.postgres import get_postgres_session
from app.models.archive_html_model import (
    ArchiveHTML,
    TextDiffResponse,
    HTMLDiffRequest,
    DiffHistoryEntry,
)
from app.models.diff_history import DiffHistory
from app.services.scrape_service import get_diff
from app.services.ai_summary import compute_ai_summary_for_diff
from app.services.ai_summary import compute_ai_summary_for_diff

# Routes related to the web scraper (scrape archives, diffs, history)
router = APIRouter(prefix="/scraper", tags=["Webscraper"])

# ─── LIST ALL LABELS ─────────────────────────────────────────────────────────────
@router.get("/labels", response_model=List[str], summary="All distinct scrape labels")
def list_labels(session: Session = Depends(get_postgres_session)):
    """
    Return all distinct labels from archived scrapes.
    Labels are typically used to group different scrape runs together.
    """
    return session.exec(select(ArchiveHTML.label).distinct()).all()


# ─── LIST SCRAPES BY LABEL ───────────────────────────────────────────────────────
@router.get(
    "/scrapes-by-label",
    response_model=List[ArchiveHTML],
    summary="All versions for one label",
)
def list_scrapes_by_label(
    label: str = Query(..., description="The label to filter by"),
    session: Session = Depends(get_postgres_session),
):
    """
    Retrieve all archived scrape versions for a given label,
    ordered by their scrape timestamp.
    """
    stmt = (
        select(ArchiveHTML)
        .where(ArchiveHTML.label == label)
        .order_by(ArchiveHTML.scraped_at)
    )
    return session.exec(stmt).all()


# ─── COMPUTE DIFF BETWEEN VERSIONS ───────────────────────────────────────────────
@router.post(
    "/diff-versions",
    response_model=TextDiffResponse,
    summary="Compute diff between two HTML/text versions",
)
def diff_html(
    payload: HTMLDiffRequest,
    background: BackgroundTasks,  # <<< inject BackgroundTasks
    session: Session = Depends(get_postgres_session),
):
    """
    Compute a textual diff between two archived HTML versions.
    - Uses scrape_service.get_diff to calculate differences
    - Persists the diff result in DiffHistory for later reference
    """
    try:
        # 1) Compute diff
        result = get_diff(payload, session)

        # 2) Persist diff in history
        rec = DiffHistory(
            old_id=payload.old_id,
            new_id=payload.new_id,
            diff_type=payload.diff_type.value,
            report=result.dict(),
            label=result.label

            # final_report stays NULL; background will fill it
            # final_report stays NULL; background will fill it
        )
        session.add(rec)
        session.commit()
        session.refresh(rec)

        # 3) kick off AI summary in the background (non-blocking)
        #    The worker must open its own DB session (as in our earlier snippet).
        try:
            background.add_task(
                compute_ai_summary_for_diff,
                int(payload.old_id),
                int(payload.new_id),
            )
        except Exception:
            # Don't fail the request if the enqueue step hiccups
            import logging
            logging.getLogger(__name__).exception("Failed to enqueue AI summary task")

        # 3) kick off AI summary in the background (non-blocking)
        #    The worker must open its own DB session (as in our earlier snippet).
        try:
            background.add_task(
                compute_ai_summary_for_diff,
                int(payload.old_id),
                int(payload.new_id),
            )
        except Exception:
            # Don't fail the request if the enqueue step hiccups
            import logging
            logging.getLogger(__name__).exception("Failed to enqueue AI summary task")

        return result


    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error computing diff: {e}")


# ─── LIST DIFF HISTORY ──────────────────────────────────────────────────────────
@router.get(
    "/diff-versions/history",
    response_model=List[DiffHistoryEntry],
    summary="History of past diffs",
)
def diff_history(session: Session = Depends(get_postgres_session)):
    """
    Retrieve the last 20 diff computations from the database.
    Converts timestamps into ISO format with the Europe/Berlin timezone.
    """
    try:
        rows = session.exec(
            select(DiffHistory)
        ).all()

        history: List[DiffHistoryEntry] = []
        for r in rows:
            ts_iso: Optional[str] = None
            if isinstance(r.timestamp, datetime):
                ts_iso = r.timestamp.astimezone(ZoneInfo("Europe/Berlin")).isoformat()

            report = TextDiffResponse(**r.report) if r.report else None

            history.append(
                DiffHistoryEntry(
                    id=str(r.id),
                    old_id=r.old_id,
                    new_id=r.new_id,
                    diff_type=r.diff_type,
                    report=report,
                    label= r.label,
                    final_report=r.final_report,
                    raw_diffs=r.raw_diffs,
                    timestamp=ts_iso,
                )
            )
        return history
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Could not load diff history: {e}")

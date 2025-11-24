# src/services/scrape_service.py

from typing import List

from fastapi import HTTPException, status
from sqlmodel import select, Session
from app.utils.html_utils import format_html_for_diff_display

from app.models.archive_html_model import DiffType, HTMLDiffRequest,ArchiveHTML, TextDiffResponse  # adjust as needed
# – If your models live in e.g. “app.models”, change the import accordingly.

def list_all_scrapes(session: Session) -> List[ArchiveHTML]:
    """
    Return a list of ArchiveHTML rows (selected columns) for overview/listing.

    Notes:
        - This uses a projection (explicit column list) instead of selecting the whole model.
        - Adjust the selected columns if your UI requires more/less data.
        - The return type annotation reflects the domain object you work with; depending on
          your ORM mapping, this may be a list of tuples/rows. Keep consistent with your usage.
    """
    statement = select(ArchiveHTML.id,ArchiveHTML.label, ArchiveHTML.name,ArchiveHTML.content,ArchiveHTML.created_at,ArchiveHTML.entities,ArchiveHTML.html_file,ArchiveHTML.job_id,ArchiveHTML.scraped_at,ArchiveHTML.title)
    results = session.exec(statement).all()  # List[ArchiveHTML]
    return results


def get_diff(payload: HTMLDiffRequest, session: Session) -> TextDiffResponse:
    """
    Given old_id, new_id, and a diff_type, fetch the appropriate fields
    from ScrapeResult and return them in a TextDiffResponse.
    Raises HTTPException if IDs not found or the chosen field is missing.
    """
    old_row = session.get(ArchiveHTML, payload.old_id)
    new_row = session.get(ArchiveHTML, payload.new_id)

    if not old_row or not new_row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or both IDs not found",
        )

    # Choose the source fields based on the requested diff type
    if payload.diff_type == DiffType.html:
        old_raw = old_row.html_file
        new_raw = new_row.html_file
        if not old_raw or not new_raw:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing HTML content for one of the IDs",
            )
        # Convert HTML to a markdown-like, human-readable text form suitable for diff views
        formatted_old = format_html_for_diff_display(old_raw)
        formatted_new = format_html_for_diff_display(new_raw)

        return TextDiffResponse(
            fileType=DiffType.html,
            oldText=formatted_old,
            newText=formatted_new,
            label= old_row.label,
            oldScreenshot=getattr(old_row, "screenshot", None),
            newScreenshot=getattr(new_row, "screenshot", None),
        )

    elif payload.diff_type == DiffType.text:
        old_raw = old_row.content
        new_raw = new_row.content
        if not old_raw or not new_raw:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Missing text_file content for one of the IDs",
            )

        #  assuming text_file is already plain text:
        return TextDiffResponse(
            fileType="text",
            oldText=old_raw,
            newText=new_raw,
            oldScreenshot=getattr(old_row, "screenshot", None),
            newScreenshot=getattr(new_row, "screenshot", None),
        )

    else:
        # Guard: unexpected enum value (should be enforced by pydantic)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported diff_type: {payload.diff_type}",
        )
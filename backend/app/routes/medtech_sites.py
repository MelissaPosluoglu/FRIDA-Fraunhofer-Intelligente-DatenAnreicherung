# app/routes/medtech_sites.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.database.postgres import get_postgres_session
from app.models.medtech_site_model import (
    MedtechSite,
    MedtechSiteCreate,
    MedtechSiteUpdate, 
)
from app.models.job_model import Job
from app.scheduler.scheduler_db import job_scheduler
from app.utils.scheduler_utils import schedule_job

# API endpoints for managing medtech sites
router = APIRouter(prefix="/medtech-sites", tags=["medtech-sites"])


# ─── HELPER ──────────────────────────────────────────────────────────────────────
def ensure_scheduler_running() -> None:
    """
    Ensure the APScheduler is started before scheduling jobs.
    """
    if not job_scheduler.scheduler.running:
        try:
            job_scheduler.load_and_start()
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to start scheduler: {e}"
            )


# ─── LIST SITES ──────────────────────────────────────────────────────────────────
@router.get("/", response_model=List[MedtechSite])
def list_sites(session: Session = Depends(get_postgres_session)) -> List[MedtechSite]:
    """
    Return all registered medtech sites ordered by creation date.
    """
    rows = session.exec(select(MedtechSite).order_by(MedtechSite.created_at.asc())).all()
    return rows


# ─── CREATE SITE ─────────────────────────────────────────────────────────────────
@router.post("/", response_model=MedtechSite, status_code=status.HTTP_201_CREATED)
def create_site(payload: MedtechSiteCreate, session: Session = Depends(get_postgres_session)) -> MedtechSite:
    """
    Create a new medtech site.
    The site URL must be unique.
    """
    # Ensure URL is unique
    if session.exec(select(MedtechSite).where(MedtechSite.url == payload.url)).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="URL existiert bereits")

    if session.exec(select(MedtechSite).where(MedtechSite.label == payload.label)).first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Label should be unique.")
    # Persist site in DB
    site = MedtechSite(**payload.model_dump())
    session.add(site)
    session.commit()
    session.refresh(site)

    return site


# ─── UPDATE SITE (PARTIAL) ───────────────────────────────────────────────────────
@router.patch("/{site_id}", response_model=MedtechSite)
def update_site(
    site_id: int,
    payload: MedtechSiteUpdate,
    session: Session = Depends(get_postgres_session),
) -> MedtechSite:
    """
    Partially update an existing medtech site (inline edit from table).
    - Allows updating selected fields
    - If URL is changed, uniqueness is validated
    """
    site = session.get(MedtechSite, site_id)
    if not site:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site nicht gefunden")

    data = payload.model_dump(exclude_unset=True)

    # Check URL uniqueness if changed
    new_url = data.get("url")
    if new_url and new_url != site.url:
        exists = session.exec(
            select(MedtechSite).where(MedtechSite.url == new_url, MedtechSite.id != site_id)
        ).first()
        if exists:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="URL existiert bereits")

    # Apply field updates
    for k, v in data.items():
        setattr(site, k, v)

    session.add(site)
    session.commit()
    session.refresh(site)
    return site


# ─── DELETE SITE ─────────────────────────────────────────────────────────────────
@router.delete("/{site_id}")
def delete_site(site_id: int, session: Session = Depends(get_postgres_session)):
    """
    Delete a medtech site by ID.
    """
    site = session.get(MedtechSite, site_id)
    if not site:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Site nicht gefunden")
    session.delete(site)
    session.commit()
    return {"ok": True}

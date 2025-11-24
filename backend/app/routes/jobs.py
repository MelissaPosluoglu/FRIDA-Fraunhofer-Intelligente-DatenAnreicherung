# backend/app/routes/jobs.py

import base64
from datetime import timedelta
import mimetypes
from sqlite3 import IntegrityError
import traceback
from types import SimpleNamespace
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlmodel import Session, select

from app.database.postgres import get_postgres_session
from app.models.job_model import Job, JobCreate, JobStatus
from app.models.archive_html_model import ArchiveHTML
from app.database.minio import get_minio_client
from app.scheduler.scheduler_db import job_scheduler
from app.utils.scheduler_utils import schedule_job

router = APIRouter(prefix="/jobs", tags=["jobs"])

# ─── HELPER ──────────────────────────────────────────────────────────────────────
def ensure_scheduler_running() -> None:
    """
    Ensure the APScheduler is started before scheduling any jobs.
    If the scheduler is not running, try to load and start it.
    """
    if not job_scheduler.scheduler.running:
        try:
            job_scheduler.load_and_start()
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Failed to start scheduler: {e}"
            )


# ─── CREATE JOB ──────────────────────────────────────────────────────────────────
@router.post("/", response_model=Job, status_code=status.HTTP_201_CREATED)
def create_job(
    job_in: JobCreate,
    session: Session = Depends(get_postgres_session),
) -> Job:
    """
    Create a new scraping job:
    1) Persist the job
    2) Register with APScheduler
    3) Return the created job
    """
    ensure_scheduler_running()

    # Prevent duplicate job names
    if session.exec(select(Job).where(Job.name == job_in.name)).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A job with this name already exists."
        )

    # Build ORM instance from payload
    job = Job.model_validate(job_in, from_attributes=True)

    # Persist first to get an ID (unique constraint on Job.name prevents races)
    try:
        session.add(job)
        session.commit()
        session.refresh(job)  # now job.id is available
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A job with this name already exists."
        )
    except Exception as e:
        session.rollback()
        print("DB error creating job")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create job: {e}"
        )

    # Try to register with the scheduler (DO NOT pass ORM instance)
    try:
        # Pass a session-free payload that still supports attribute access
        schedule_job(
                job_scheduler.scheduler,
                job_id=job.id,
                interval_minutes=job.interval_minutes or 60,
                run_now=True,
            )


        # Keep it pending; the scheduled run will set SUCCESS/FAILURE
        job.status = JobStatus.PENDING
        job.lastError = ""

    except Exception as e:
        print(f"Failed to schedule job {job.id}")
        job.status = JobStatus.FAILURE
        job.lastError = "".join(traceback.format_exception(type(e), e, e.__traceback__))

    # Persist final status
    try:
        session.add(job)
        session.commit()
        session.refresh(job)
    except Exception as e:
        session.rollback()
        print("DB error updating job status after scheduling")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to finalize job creation: {e}"
        )

    return job

# ─── LIST JOBS ───────────────────────────────────────────────────────────────────
@router.get(
    "/",
    response_model=List[Job],
)
def list_jobs(
    session: Session = Depends(get_postgres_session),
) -> List[Job]:
    """
    List all configured scraping jobs.
    """
    return session.exec(select(Job)).all()


@router.get("/{job_id}", response_model=Job)
def get_job(job_id: int, session: Session = Depends(get_postgres_session)) -> Job:
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


# ─── DELETE JOB ──────────────────────────────────────────────────────────────────
@router.delete(
    "/{job_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_job(
    job_id: int,
    session: Session = Depends(get_postgres_session),
) -> None:
    """
    Delete a scraping job by its ID:
    - Remove it from APScheduler
    - Delete related archived HTML records
    - Remove the job entry itself from the DB
    """
    job = session.get(Job, job_id)
    if not job:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job not found."
        )

    # Remove from scheduler
    # Remove periodic + bootstrap jobs (they use id pattern job:<id> / job:<id>:bootstrap)
    for sched_id in [f"job:{job_id}", f"job:{job_id}:bootstrap"]:
        try:
            job_scheduler.scheduler.remove_job(sched_id)
        except Exception:
            pass

    # Delete archived HTML records
    archives = session.exec(
        select(ArchiveHTML).where(ArchiveHTML.job_id == job_id)
    ).all()
    for entry in archives:
        session.delete(entry)
    session.commit()

    # Delete the job record
    session.delete(job)
    session.commit()
    return None


# ─── GET LAST SCRAPED ARCHIVE ENTRY ──────────────────────────────────────────────
@router.get(
    "/archive/{job_id}",
    response_model=dict,
    status_code=status.HTTP_200_OK
)
def get_scraped_job(
    job_id: int,
    session: Session = Depends(get_postgres_session),
) -> dict:

    """
    Fetch the latest archive entry for a given job.
    Includes:
    - Title, label, URL, HTML content, entities, timestamp
    - Base64-encoded screenshot (if available), embedded as data URL
    """
    entry = session.exec(
        select(ArchiveHTML)
        .where(ArchiveHTML.job_id == job_id)
        .order_by(ArchiveHTML.scraped_at.desc())
    ).first()

    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No archive entry found for this job."
        )

    # Build data URL if we have a screenshot object name
    data_url = None
    if entry.screenshot:
        bucket =  "webscraper-screenshots"
        mc = get_minio_client()
        obj = mc.get_object(bucket, entry.screenshot)
        try:
            data = obj.read()
        finally:
            try:
                obj.close(); obj.release_conn()
            except Exception:
                pass

        mime = mimetypes.guess_type(entry.screenshot)[0] or "image/png"
        b64 = base64.b64encode(data).decode("ascii")
        data_url = f"data:{mime};base64,{b64}"

    return {
        "id": entry.id,
        "title": entry.title,
        "label": entry.label,
        "url": entry.url,
        "content": entry.content,
        "entities": entry.entities,
        "scraped_at": entry.scraped_at,
        # keep original if you still store one, but send the inlined version
        "screenshot": data_url,  # <— frontend can use directly
    }
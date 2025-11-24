# app/scheduler/utils.py
from datetime import datetime, timezone
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from sqlmodel import Session
from app.database.postgres import engine  # import your engine here
from app.models.job_model import Job, JobStatus
from app.services.webscraper import run_scraping_job
import traceback


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _summarize_exception(e: Exception, max_chars: int = 800) -> str:
    """
    Make a concise, user-facing error string:
    - take str(e)
    - strip verbose Playwright 'Call log:' section
    - truncate to max_chars
    """
    msg = str(e) or e.__class__.__name__
    # Playwright errors include a long "Call log:" section; drop it
    if "Call log:" in msg:
        msg = msg.split("Call log:")[0].rstrip()
    # Compact multiple blank lines
    lines = [ln.rstrip() for ln in msg.splitlines() if ln.strip() != ""]
    summary = "\n".join(lines[:12])  # keep a dozen lines max
    if len(summary) > max_chars:
        summary = summary[: max_chars - 1] + "…"
    # Always include the exception class for context
    return f"{e.__class__.__name__}: {summary}"

def timed_run(job_id: int) -> None:
    """
    Run a single scraping cycle and PERSIST the result to the DB.
    This function owns its own DB session (thread-safe).
    """
    session: Session | None = None
    try:
        session = Session(engine)
        job = session.get(Job, job_id)
        if not job:
            return  # job was deleted?

        try:
            # Run the scraper. Pass a lightweight object if needed,
            # or pass 'job' but do NOT use the same session inside the scraper.
            run_scraping_job(job)

            job.status = JobStatus.SUCCESS
            job.lastError = ""  # empty string == no error

        except Exception as e:
            job.status = JobStatus.FAILURE
            job.lastError = _summarize_exception(e)

        job.lastRun = utcnow()
        session.add(job)
        session.commit()

    except Exception:
        if session:
            session.rollback()
        raise
    finally:
        if session:
            session.close()


def schedule_job(
    scheduler: BackgroundScheduler,
    *,
    job_id: int,
    interval_minutes: int,
    run_now: bool = True,
) -> None:
    """
    Register periodic run by ID. Optionally fire an immediate run so the UI
    doesn't sit at PENDING for a full interval.
    """
    if not interval_minutes or interval_minutes <= 0:
        return

    # periodic
    scheduler.add_job(
        func=timed_run,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id=f"job:{job_id}",
        args=[job_id],
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=300,
        max_instances=1,
    )

    # immediate bootstrap run
    if run_now:
        scheduler.add_job(
            func=timed_run,
            trigger="date",
            run_date=utcnow(),
            id=f"job:{job_id}:bootstrap",
            args=[job_id],
            replace_existing=True,
            misfire_grace_time=300,
        )

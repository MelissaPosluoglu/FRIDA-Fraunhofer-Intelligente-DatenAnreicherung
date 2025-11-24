# app/scheduler/scheduler_db.py

from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from sqlmodel import select

# ❗️Use the context manager helper, not the FastAPI dependency
from app.database.postgres import db_session

from app.models.job_model import Job
from app.services.webscraper import run_scraping_job
from app.utils.scheduler_utils import schedule_job


# ─── JOB SCHEDULER CLASS ─────────────────────────────────────────────────────────
class JobScheduler:
    """
    Wrapper around APScheduler to manage scraping jobs.
    Responsible for:
    - Starting the scheduler
    - Loading jobs from the database
    - Registering jobs with APScheduler
    """
    def __init__(self):
        # Background scheduler with safe defaults
        self.scheduler = BackgroundScheduler(
            timezone="UTC",
            job_defaults={
                "coalesce": True,       # Merge missed runs into one
                "max_instances": 1,     # Prevent concurrent runs of same job
                "misfire_grace_time": 300,  # 5 minutes grace period
            },
        )

    def timed_run(self, job: Job):
        """
        Run a scraping job inside a try/except wrapper.
        This is the actual callback executed by APScheduler.
        """
        try:
            run_scraping_job(job)
        except Exception as e:
            print(f"Error in job {getattr(job, 'name', job)}: {e}")

    def load_and_start(self):
        """
        Start the scheduler (if not running) and load jobs from the DB.
        Each job is then scheduled using the provided utility.
        """
        try:
            # Start scheduler first (idempotent)
            if not self.scheduler.running:
                self.scheduler.start()

            # Load jobs from DB using a real session context manager
            with db_session() as session:
                jobs = session.exec(select(Job)).all()

            # Schedule each job (your utility decides the trigger/callback)
            for job in jobs:
                try:
                    schedule_job(
                        self.scheduler,
                        job_id=job.id,
                        interval_minutes=job.interval_minutes or 60,
                        run_now=False,  # avoid burst of immediate runs on startup
                    )
                except Exception as e:
                    print(f"Error scheduling job {getattr(job,'id',None)} during startup: {e}")

        except Exception as e:
            print(f"Error starting scheduler: {e}")
            raise


# ─── EXPORT SINGLETON INSTANCE ───────────────────────────────────────────────────
job_scheduler = JobScheduler()

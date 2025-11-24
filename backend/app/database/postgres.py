from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from threading import Lock
from typing import Generator

from sqlmodel import create_engine, Session, SQLModel, select  # select kept if used elsewhere
from app.config import settings
from app.models.archive_html_model import ArchiveHTML
from app.models.rental_offer_model import RentalOffer

# Create global DB engine with tuned connection pool
engine = create_engine(
    settings.POSTGRES_URL,
    echo=False,
    pool_pre_ping=True,
    pool_size=20,        # default is 5
    max_overflow=20,     # default is 10
    pool_timeout=60,     # wait longer before raising
    pool_recycle=1800,   # recycle every 30 min
    pool_use_lifo=True,  # helps under bursts
)

# One-time metadata init guard (avoid doing this per request) + thread-safe
__db_initialized = False
__init_lock = Lock()

# Ensure tables are created once
def _ensure_metadata() -> None:
    global __db_initialized
    if not __db_initialized:
        with __init_lock:
            if not __db_initialized:
                SQLModel.metadata.create_all(engine)
                __db_initialized = True

# FastAPI dependency session (auto-close after request)
def get_postgres_session() -> Generator[Session, None, None]:
    """
    FastAPI-style dependency:
      Depends(get_postgres_session) -> yields a Session, auto-closes after the request.
    Ensures tables once, returns connections to the pool, avoids leaks/timeouts.
    """
    _ensure_metadata()
    session = Session(engine)
    try:
        yield session
    except Exception:
        # Make sure we don't leave transactions open on errors
        session.rollback()
        raise
    finally:
        # Always return the connection to the pool
        session.close()


# Direct session for scripts or background jobs

def get_postgres_session_direct() -> Session:
    """
    Returns a real Session (NOT a generator). You must close it or use db_session().
    """
    _ensure_metadata()
    return Session(engine)

# Context manager for one-off DB operations
@contextmanager
def db_session(commit: bool = False) -> Generator[Session, None, None]:
    """
    Context manager for one-off operations.

        with db_session(commit=True) as s:
            s.add(obj)
            s.refresh(obj)

    If commit=True, commits on success and rolls back on exception.
    Always closes the session.
    """
    _ensure_metadata()
    s = Session(engine)
    try:
        yield s
        if commit:
            s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()


# ----------------------------- Helper functions ------------------------------

# Save HTML diff to ArchiveHTML
def save_diff_to_db(old: str, new: str, diff_text: str) -> None:
    # Use a real Session (not the DI generator)
    with db_session() as session:
        # Wir speichern die Diff-Datei als eigenen Eintrag, mit Metadaten
        archive = ArchiveHTML(
            date=datetime.utcnow().strftime("%Y%m%d"),
            timestamp=datetime.utcnow().strftime("%Y%m%d%H%M%S"),
            filename=f"diff_{old}_vs_{new}.txt",
            bucket="diffs",
            html=diff_text,
        )
        session.add(archive)
        session.commit()
        session.refresh(archive)
        print(f"[diff] Diff saved in DB with id {archive.id}")

# Download object from MinIO (helper wrapper)
def download_file_from_minio(bucket_name: str, object_name: str) -> str:
    from app.database.minio import get_minio_client
    minio_client = get_minio_client()
    response = minio_client.get_object(bucket_name, object_name)
    data = response.read()
    response.close()
    return data.decode("utf-8")


# Save scraping result into ArchiveHTML
def save_scrape_result_to_db(entry: dict, job) -> int:
    # Use a real Session (not the DI generator)
    with db_session() as session:
        # entities als JSON speichern
        scrape_result = ArchiveHTML(
            url=entry["url"],
            title=entry["title"],
            label=entry["label"],
            content=entry["content"],
            entities=entry["entities"],
            screenshot=entry["screenshot"],
            scraped_at=entry.get("scraped_at", datetime.utcnow()),
            job_name=entry["job_name"],
            html_file=entry.get("html_file"),
            job_id=job.id,
        )
        session.add(scrape_result)
        session.commit()
        session.refresh(scrape_result)
        return scrape_result.id


# Save rental offer into RentalOffer table
def save_rental_offer_to_db(offer: dict) -> int:
    """
    Save a rental offer dict into the DB.
    Returns: ID of the stored offer.
    """
    # Use a real Session (not the DI generator)
    with db_session() as session:
        rental_offer = RentalOffer(
            anbieter=offer["anbieter"],
            modell=offer.get("modell"),
            kategorie=offer.get("kategorie"),
            preis_gesamt=offer.get("preis_gesamt"),
            preis_pro_tag=offer.get("preis_pro_tag"),
            inklusive_km=offer.get("inklusive_km"),
            preis_pro_km=offer.get("preis_pro_km"),
        )
        session.add(rental_offer)
        session.commit()
        session.refresh(rental_offer)
        return rental_offer.id

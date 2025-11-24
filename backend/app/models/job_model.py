# app/models/job_model.py
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from sqlalchemy import UniqueConstraint, Text
from sqlmodel import SQLModel, Field


# -----------------------------
# Enum for job status (DB-safe)
# -----------------------------
class JobStatus(str, Enum):
    PENDING = "PENDING"
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"


# -----------------------------
# Base schema for scraping jobs
# -----------------------------
class JobBase(SQLModel):
    # Use index + unique constraint (see __table_args__) for race-safety
    name: str
    url: str

    # Keep your camelCase for frontend compatibility
    lastRun: Optional[datetime] = None

    label:str

    # Use Enum instead of Literal[...] to avoid issubclass() error
    status: JobStatus = Field(default=JobStatus.PENDING)

    # Store full tracebacks comfortably; map to TEXT to avoid length limits
    lastError: str = Field(default="")

    interval_minutes: int

# Schema used when creating a new job
class JobCreate(JobBase):
    """Schema for creating a new scraping job."""
    pass


class Job(JobBase, table=True):
    """
    Database model for a scraping job.
    """
    __table_args__ = (
        {"extend_existing": True},
    )

    id: Optional[int] = Field(
        default=None,
        primary_key=True,
        description="Primary key: unique job identifier",
    )

    created_at: datetime = Field(
        default_factory=datetime.utcnow,
        description="Timestamp when the job was created (UTC)",
    )

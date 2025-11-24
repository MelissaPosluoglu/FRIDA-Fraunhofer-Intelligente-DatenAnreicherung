from __future__ import annotations
from typing import Optional, Any
from datetime import datetime, timezone

from sqlalchemy import Column, JSON, DateTime, Index
from sqlmodel import SQLModel, Field

# -----------------------------
# DiffHistory table
# -----------------------------
class DiffHistory(SQLModel, table=True):
    __tablename__ = "diff_history"
    __table_args__ = (
        # Index for fast lookup by (old_id, new_id) + ordering by timestamp
        Index("ix_diff_history_old_new_ts", "old_id", "new_id", "timestamp"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)  # auto-increment

    # ✅ make them integers to match your AISummaryRequest and queries
    old_id: int = Field(index=True)
    new_id: int = Field(index=True)

    label: str = Field(index=True)

    # Type of diff (e.g. "html" / "text")
    diff_type: str = Field(index=True)

    # Stored results
    report: Optional[Any] = Field(default=None, sa_column=Column(JSON))     # initial diff output
    final_report: Optional[str] = None               # optional AI summary                       
    raw_diffs: Optional[Any] = Field(default=None, sa_column=Column(JSON)) # raw diff chunks

    # UTC timestamp when diff was created
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )

    # when the user triggers /ai-summary
    summary_saved_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )

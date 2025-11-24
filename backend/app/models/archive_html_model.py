from enum import Enum
from typing import Optional, List
from datetime import datetime

from pydantic import BaseModel
from sqlmodel import SQLModel, Field, Column
from sqlalchemy.dialects.postgresql import JSONB


# -----------------------------
# Pydantic models (Frontend/DIFF)
# -----------------------------

# Type of diff that can be generated
class DiffType(str, Enum):
    html = "html"
    text = "text"

# Summary of a stored scrape (for dropdowns, etc.)
class ScrapeSummary(BaseModel):
  
    id: int
    title: str

# Response shape of a diff computation
class TextDiffResponse(BaseModel):
    
    fileType: DiffType
    oldText: str
    label:str
    newText: str
    oldScreenshot: Optional[str] = None   # optional screenshot of old version
    newScreenshot: Optional[str] = None   # optional screenshot of new version


# Request payload for computing a diff
class HTMLDiffRequest(BaseModel):
    old_id: int
    new_id: int
    diff_type: DiffType

# Stored diff history entry (from MongoDB)
class DiffHistoryEntry(BaseModel):
    id: str                   # MongoDB ObjectId as string
    old_id: int
    new_id: int
    label:str
    report: Optional[TextDiffResponse] = None
    diff_type: str
    final_report: Optional[str] = None  # optional AI-generated summary
    raw_diffs:Optional[str] = None      # raw diff text
    timestamp: datetime


# -----------------------------
# SQLModel table (DB storage)
# -----------------------------

# Archive of persisted HTML scrapes
class ArchiveHTML(SQLModel, table=True):
    """
    Persistiertes HTML-Snippet eines Scrape-Jobs.
    """
    id: Optional[int] = Field(default=None, primary_key=True)
    job_id: int                    # FK → Job.id
    job_name: str
    url: str    
    label: str
    title: str
    content: str
    entities: List[List[str]] = Field(   # structured entities (stored as JSONB)
        sa_column=Column("entities", JSONB, nullable=False),
        default_factory=list
    )
    screenshot: str
    scraped_at: datetime
    html_file: str
    created_at: datetime = Field(default_factory=datetime.utcnow)

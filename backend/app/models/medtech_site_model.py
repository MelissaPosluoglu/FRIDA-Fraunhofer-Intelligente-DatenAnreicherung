# app/models/medtech_site_model.py
from typing import Optional
from datetime import datetime
from sqlmodel import SQLModel, Field

# -----------------------------
# Base schema for Medtech sites
# -----------------------------
class MedtechSiteBase(SQLModel):
    name: str
    topic: str
    url: str
    label:str
    last_scrape: Optional[str] = None

# Schema used when creating a new site
class MedtechSiteCreate(MedtechSiteBase):
    pass

# Update schema – all fields optional
class MedtechSiteUpdate(SQLModel):
    name: Optional[str] = None
    topic: Optional[str] = None
    url: Optional[str] = None
    label:Optional[str]=None

# -----------------------------
# MedtechSite table
# -----------------------------
class MedtechSite(MedtechSiteBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=datetime.utcnow, description="Created (UTC)")
    updated_at: datetime = Field(
        default_factory=datetime.utcnow,
        sa_column_kwargs={"onupdate": datetime.utcnow},
        description="Updated (UTC)"
    )

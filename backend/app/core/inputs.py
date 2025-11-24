from typing import Optional
from pydantic import BaseModel, Field

# Base URL for FDA warning letters
FDA_BASE_URL = "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters"


class FdaQuery(BaseModel):
    # Query parameters for FDA warning letters
    issuing_office: str = Field(default="", description="e.g., 'Center for Drug Evaluation and Research'")
    letter_issue_date: str = Field(default="", description="YYYY-MM-DD or range; optional")
    posted_date: str = Field(default="", description="YYYY-MM-DD or range; optional")
    letter_type: str = Field(default="", description="e.g., 'Warning Letter'; optional")
    year: str = Field(default="", description="4-digit year; optional")
    url: str = Field(default=FDA_BASE_URL, description="Results page URL (defaults to FDA warning letters)")


# ========= Existing, unchanged =========
# Input for creating a scraping job
class ScrapeJobInput(BaseModel):
    job_name: Optional[str] 
    label: Optional[str] 
    url: Optional[str] 
    interval: Optional[str] 
    user_id: Optional[str] 


class MietwagenQuery(BaseModel):
    """Incrementally collected rental search parameters.

    All fields optional so that the LLM (structured extraction) is NOT forced
    to hallucinate values just to satisfy a schema. We merge successive turns
    into memory (state["mietwagen_typed"]). When all required fields are
    present and valid we trigger the search.
    """
    url: Optional[str] = None            # Target website (domain or full URL)
    pickup: Optional[str] = None         # Pickup location / station
    start: Optional[str] = None          # Start date (YYYY-MM-DD)
    end: Optional[str] = None            # End date (YYYY-MM-DD, must be after start)
    vehicle: Optional[str] = None        # Optional vehicle type

from pydantic import BaseModel
from typing import Optional


# ─── FDA FILTER SCHEMA ──────────────────────────────────────────────────────────
class FDAFilter(BaseModel):
    """
    Represents filter options that can be applied when scraping
    FDA Warning Letters from the official FDA site.
    
    All fields are optional, since not every query needs every filter.
    """

    issuing_office: Optional[str] = None
    # Example: "CDER" (Center for Drug Evaluation and Research)

    letter_issue_range: Optional[str] = None
    # Example: "1" = Last 7 Days (depends on FDA dropdown encoding)

    letter_type: Optional[str] = None
    # Example: "Response Letters" (dropdown option)

    change_date_range: Optional[str] = None
    # Example: "2" = Last 30 Days (depends on FDA dropdown encoding)

    letter_issue_year: Optional[str] = None
    # Example: "2024"

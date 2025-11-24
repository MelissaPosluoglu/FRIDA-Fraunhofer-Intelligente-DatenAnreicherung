from pydantic import BaseModel
from typing import List


# ─── SINGLE DROPDOWN OPTION ──────────────────────────────────────────────────────
class DropdownOption(BaseModel):
    """
    Represents a single option inside a dropdown menu.
    Example:
    - label: "Response Letters" (what the user sees)
    - value: "Response Letters" or "1" (the underlying value sent to backend)
    """
    label: str
    value: str


# ─── DROPDOWN FIELD (WITH MULTIPLE OPTIONS) ──────────────────────────────────────
class DropdownField(BaseModel):
    """
    Represents a dropdown field extracted from an HTML page.
    Example:
    - field_name: "letter_type" (semantic identifier for the field)
    - select_id: "lcds-datatable-filter--letter" (the HTML <select> element ID)
    - options: list of DropdownOption objects
    """
    field_name: str
    select_id: str
    options: List[DropdownOption]


# ─── COLLECTION OF ALL DROPDOWNS ─────────────────────────────────────────────────
class AllDropdowns(BaseModel):
    """
    Container schema that groups all dropdown fields from a page.
    """
    dropdowns: List[DropdownField]

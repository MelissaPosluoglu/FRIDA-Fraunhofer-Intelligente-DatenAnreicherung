from typing import Optional
from sqlmodel import SQLModel, Field


# -----------------------------
# RentalOffer table
# -----------------------------
class RentalOffer(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)

    # Provider info
    anbieter: str
    modell: Optional[str] = None
    kategorie: Optional[str] = None

    # Pricing
    preis_gesamt: Optional[float] = None        # total price
    preis_pro_tag: Optional[float] = None       # per-day price 
    inklusive_km: Optional[int] = None          # included kilometers
    preis_pro_km: Optional[float] = None        # price per extra km

from typing import List, Literal, Optional
from pydantic import BaseModel, Field, HttpUrl

# ----- Summarizer -----
class SummaryOut(BaseModel):
    # Output of summarizer node
    text: str = Field(..., description="Concise, plain summary of the chat history")

# ----- Router -----
class RouteOut(BaseModel):
     # Router decision output
    use_case: Literal["fda_letters", "mietwagen", "scraping", "general"]
    confidence: Optional[float] = None


# ----- FDA Warning Letters -----
class FdaLetter(BaseModel):
    # Single FDA warning letter
    posted_date: Optional[str] = None           # ISO "YYYY-MM-DD" if available
    letter_issue_date: Optional[str] = None     # ISO "YYYY-MM-DD" if available
    company_name: Optional[str] = None
    issuing_office: Optional[str] = None
    subject: Optional[str] = None
    link: Optional[str] = None              # absolute URL to the letter

class FdaLetters(BaseModel):
    # Collection of FDA warning letters
    warning_letters: List[FdaLetter] = Field(default_factory=list)
    extracted_content: Optional[str] = None  

class FDAAnswer(BaseModel):
    # Answer payload for FDA queries
    kind: Literal["question","results"]
    question: Optional[str] = None
    count: Optional[int] = None

# ----- Mietwagen ----- car_name, category, price, detail_url, pickup, start, end}
class Offer(BaseModel):
    # Single car rental offer
    car_name: Optional[str] = Field(default=None)   # allow None; we can drop or coerce later
    category: Optional[str] = None
    price: float
    detail_url: Optional[str] = None
    pickup: Optional[str] = None
    start: Optional[str] = None
    end: Optional[str] = None

class Offers(BaseModel):
    # Collection of offers with optional raw content
    offers: List[Offer] = Field(default_factory=list)
    extracted_content: str = ""  # url; keep empty string on failure
    car_screenshot_key: Optional[str] = None
    agent_gif_key: Optional[str] = None
  

class MietwagenAnswer(BaseModel):
    # Answer payload for car rental queries
    kind: Literal["question","offers"]
    question: Optional[str] = None
    offers: Optional[List[Offer]] = None
    car_screenshot_key: Optional[str] = None  # MinIO object key of stored screenshot
    screenshot_data_url: Optional[str] = None  # Inline data URL (base64) for immediate display
    agent_gif_key: Optional[str] = None  # MinIO object key for agent history GIF (if available)

# ----- Scraping -----
class ScrapeAck(BaseModel):
    # Acknowledgement of a scraping job creation
    job_id: Optional[str] = None
    job_name: Optional[str] = None
    label: Optional[str] = None
    url: Optional[str] = None
    interval: Optional[int] = None

class ScrapeAnswer(BaseModel):
    # Answer payload for scraping actions
    kind: Literal["question","ack"]
    question: Optional[str] = None
    ack: Optional[ScrapeAck] = None

# ----- General -----
class GeneralAnswer(BaseModel):
    # Generic answer when no special domain applies
    kind: Literal["question","answer"]
    question: Optional[str] = None
    answer: Optional[str] = None

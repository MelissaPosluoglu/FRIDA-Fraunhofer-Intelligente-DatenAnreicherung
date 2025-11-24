# app/routes/fda_scraper_route.py

from fastapi import APIRouter, Body, Query
from fastapi.responses import JSONResponse

# 1) Import the Pydantic schema for filter validation
from app.schemas.fda_filter import FDAFilter

# Import scraping and LLM-based helper services
from app.services.webscraper import extract_dropdowns_from_fda_page, scraping_with_dynamic_filters
from app.services.llm_filter_suggester import build_llm_prompt, generate_fda_filters

router = APIRouter()

# ─── SCRAPE WITH EXPLICIT FILTERS ────────────────────────────────────────────────
@router.post("/fda/scrape")
def scrape_with_filters(filters: FDAFilter):
    """
    Scrape FDA Warning Letters with dynamic filters (e.g. year, office, etc.)
    and return the full HTML result.
    """
    result = scraping_with_dynamic_filters(filters)

    # If the service already returns a JSONResponse, just pass it through
    if isinstance(result, JSONResponse):
        return result

    # Otherwise, treat it as raw HTML
    html_snippet: str = result

    return {
        "status": "success",
        "length": len(html_snippet),
        "html": html_snippet
    }


# ─── GENERATE FILTERS USING LLM ──────────────────────────────────────────────────
@router.post("/fda/suggest-filters")
def suggest_filters_with_llm(
    prompt: str = Body(..., embed=True),
    url: str = Body("https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters", embed=True)
):
    """
    Let an LLM (e.g., Ollama) suggest meaningful FDA filters based on a user prompt.
    Dropdown options from the FDA site are automatically injected into the LLM prompt.
    """
    dropdowns = extract_dropdowns_from_fda_page(url)
    full_prompt = build_llm_prompt(user_prompt=prompt, dropdowns=dropdowns)
    filters_dict = generate_fda_filters(prompt=full_prompt, system_prompt="")
    return filters_dict

# ─── END-TO-END SCRAPE VIA PROMPT ────────────────────────────────────────────────
@router.post("/api/fda/scrape-with-prompt")
def scrape_from_prompt(
    prompt: str = Body(..., embed=True),
    url: str = Body("https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters", embed=True)
):
    """
    Use a natural language prompt to:
    - Generate suitable FDA filters with the help of an LLM
    - Immediately perform a scraping process with those filters
    """
    dropdowns = extract_dropdowns_from_fda_page(url)
    full_prompt = build_llm_prompt(user_prompt=prompt, dropdowns=dropdowns)
    filters_dict = generate_fda_filters(prompt=full_prompt, system_prompt="")
    filters = FDAFilter(**filters_dict)
    result = scraping_with_dynamic_filters(filters)
    return result


# ─── FETCH DROPDOWN OPTIONS ──────────────────────────────────────────────────────
@router.get("/api/fda/dropdowns")
def get_fda_dropdowns(
    url: str = Query(
        default="https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters",
        description="FDA-URL mit Dropdown-Filtern"
    )
):
    """
    Return structured dropdown options from the FDA Warning Letters page.
    The target URL can be passed as a query parameter.
    """
    dropdowns = extract_dropdowns_from_fda_page(url)
    return dropdowns

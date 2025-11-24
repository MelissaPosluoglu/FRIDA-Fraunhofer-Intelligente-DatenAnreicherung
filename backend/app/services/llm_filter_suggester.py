import requests
import json
import re
from app.config import settings
from app.schemas.dropdown_options import DropdownField, DropdownOption, AllDropdowns

# Read Ollama connection settings from app configuration
OLLAMA_HOST = settings.OLLAMA_HOST
MODEL_NAME = settings.OLLAMA_MODEL


def generate_fda_filters(prompt: str, system_prompt: str = "") -> dict:
    """
    Call an Ollama-compatible text-generation endpoint to extract FDA Warning Letter
    filter values from a natural language prompt.

    Notes:
        - This function expects the Ollama server to be reachable at OLLAMA_HOST and the
          model name to be set in MODEL_NAME.
        - The model is instructed to produce (or include) a JSON object; we use a simple
          regex to extract the first {...} block and parse it.
        - If parsing fails or fields are missing, we fall back to an empty dict / None values.
    """
    if not system_prompt:
        # Default instruction guiding the model to return a filter JSON
        system_prompt = """
Du bist ein FDA-Warning-Letter-Filterassistent. Analysiere den folgenden Prompt und gib passende Filter als JSON zurück.
Erlaubte Keys: issuing_office, letter_issue_range, letter_type, change_date_range, letter_issue_year.
Beispiel: {"issuing_office": "CDER", "letter_type": "Response Letters", "letter_issue_year": "2024"}
Wenn ein Filter nicht explizit erwähnt wird, gib null zurück.
"""

    # Build a full URL for the Ollama "generate" endpoint
    # Ensure protocol is present; default to http:// if missing
    url = OLLAMA_HOST
    print(url) # debug output
    if not url.startswith("http://") and not url.startswith("https://"):
        url = f"http://{url}"
    print(url) # debug output

    # Ensure the path ends with /api/generate
    if not url.rstrip("/").endswith("api/generate"):
        url = url.rstrip("/") + "/api/generate"
    print(url)

    # Compose request payload according to Ollama's REST API
    data = {
        "model": MODEL_NAME,
        "prompt": f"{system_prompt.strip()}\n\n{prompt}\n\nFilter-JSON:",
        "stream": False
    }

    # Execute the request and raise for non-2xx responses
    response = requests.post(url, json=data)
    response.raise_for_status()

    # Extract the raw text returned by Ollama
    raw_output = response.json()["response"].strip()

    # Try to extract a JSON object from the raw text using a naive {...} match
    try:
        json_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
        if json_match:
            filters = json.loads(json_match.group(0))
        else:
            filters = {}
    except Exception as e:
        # If the model returned non-JSON or malformed JSON, fall back gracefully
        print("⚠️ JSON parsing failed:", e)
        filters = {}
    except Exception:
        # Redundant catch; kept to mirror original structure
        filters = {}
    
    # Return only the allowed keys; default to None if not present
    return {
        "issuing_office": filters.get("issuing_office"),
        "letter_issue_range": filters.get("letter_issue_range"),
        "letter_type": filters.get("letter_type"),
        "change_date_range": filters.get("change_date_range"),
        "letter_issue_year": filters.get("letter_issue_year")
    }


def build_llm_prompt(user_prompt: str, dropdowns: AllDropdowns) -> str:
    """
    Build an expanded prompt for the LLM that enumerates all available dropdown options.

    The idea is to give the model full visibility of valid values so it can
    pick consistent, schema-compliant outputs when generating filter JSON.

    Returns:
        str: A single prompt string that includes the user query and the enumerated options.
    """
    prompt = user_prompt.strip() + "\n\nHier sind die verfügbaren Optionen für die Filter:\n"
    
    # Enumerate each dropdown and its options as "label -> value" pairs
    for dropdown in dropdowns.dropdowns:
        prompt += f"- {dropdown.field_name} ({dropdown.select_id}):\n"
        for option in dropdown.options:
            prompt += f"  • {option.label} -> {option.value}\n"

    prompt += "\nBitte wähle geeignete Werte (value) für jedes Feld. Lass ein Feld leer, wenn es nicht gebraucht wird."
    return prompt
import os
import re
import requests
import json
import datetime
import calendar
from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from typing import Optional, Dict, Any
from app.config import settings

# ─── ROUTER SETUP ────────────────────────────────────────────────────────────────
router = APIRouter(prefix="/extract", tags=["Extraction"])

# Configure Ollama host/model from settings
OLLAMA_HOST = settings.OLLAMA_HOST
MODEL = settings.OLLAMA_MODEL
if OLLAMA_HOST:
    print(f"Verwende Ollama-Host: {OLLAMA_HOST}")
    os.environ['OLLAMA_HOST'] = OLLAMA_HOST

import ollama
# ─── CONSTANTS ───────────────────────────────────────────────────────────────────
# Values considered as "missing" or invalid
MISSING_VALUES = {None, "", "nicht angegeben", "unbekannt", "n/a", "unbestimmt"}

# User-facing clarification questions for missing fields
MISSING_FIELD_QUESTIONS = {
    "ort": "Wo möchten Sie das Auto abholen?",
    "zeitraum": "Für welchen Zeitraum soll das Fahrzeug gebucht werden?",
    "fahrzeugart": "Welche Fahrzeugart wünschen Sie?",
    "laufleistung_km": "Wie viele Kilometer planen Sie zu fahren?"
}

# ─── REQUEST/RESPONSE MODELS ─────────────────────────────────────────────────────
class ExtractRequest(BaseModel):
    """Incoming request containing free text and optional pre-filled slots."""
    text: str
    slots: Optional[Dict[str, Any]] = None

class ExtractResponse(BaseModel):
    """Structured response containing extracted rental information."""
    ort: str
    zeitraum: str
    fahrzeugart: str
    laufleistung_km: int

# ─── SYSTEM PROMPT ───────────────────────────────────────────────────────────────
SYSTEM_PROMPT = """
Du bist ein Agent, der aus deutschem Freitext die vier Felder
• Ort
• Zeitraum (z.B. "2025-07-01 bis 2025-07-31")
• Fahrzeugart
• erwartete Laufleistung in km (als Zahl)
extrahiert. Antworte **nur** mit gültigem JSON, z.B.:

{
  "ort": "Köln",
  "zeitraum": "2025-07-01 bis 2025-07-31",
  "fahrzeugart": "Elektro-SUV",
  "laufleistung_km": 2000
}
"""

# ─── ENDPOINT ────────────────────────────────────────────────────────────────────
@router.post("/", response_model=ExtractResponse)
async def extract_slots(req: ExtractRequest):
    """
    Extract structured slot values from free text.
    - Detects months in natural language and converts them into date ranges
    - Sends text to the Ollama LLM to parse structured JSON
    - Returns missing field questions if extraction is incomplete
    """
    # 1) Validate input text
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Bitte gib einen Beschreibungstext ein.")

    # 1a) Month detection (maps German month names to YYYY-MM-DD date ranges)
    month_map = {
        "januar": 1, "februar": 2, "märz": 3, "april": 4,
        "mai": 5, "juni": 6, "juli": 7, "august": 8,
        "september": 9, "oktober": 10, "november": 11, "dezember": 12
    }
    text_low = req.text.lower()
    for name, num in month_map.items():
        if name in text_low:
            year = datetime.date.today().year
            first = f"{year}-{num:02d}-01"
            last_day = calendar.monthrange(year, num)[1]
            last   = f"{year}-{num:02d}-{last_day}"
            req.slots = req.slots or {}
            req.slots["zeitraum"] = f"{first} bis {last}"
            break

    # 2) Merge old slots with new text
    payload = { **(req.slots or {}), "text": text_low.strip() }
    prompt  = SYSTEM_PROMPT.strip() + "\n\n" + payload["text"]

    try:
        # 3) Call LLM via ollama.chat
        response = ollama.chat(
            model=MODEL,
            messages=[{'role': 'user', 'content': prompt}],
        )
        raw_output = response['message']['content'].strip()
        print("LLM Response:", raw_output)

        # Try to extract JSON object from the model output
        try:
            json_match = re.search(r'\{.*\}', raw_output, re.DOTALL)
            if json_match:
                data = json.loads(json_match.group(0))
            else:
                data = {}
        except Exception as e:
            print("⚠️ JSON parsing failed:", e)
            data = {}

        # 4) Check for missing fields
        missing = []
        found: Dict[str, Any] = {}
        for f in ("ort","zeitraum","fahrzeugart","laufleistung_km"):
            val = data.get(f, None)
            if f not in data \
               or val is None \
               or (isinstance(val, str) and not val.strip()) \
               or str(val).lower() in MISSING_VALUES:
                missing.append(f)
            else:
                found[f] = int(val) if f == "laufleistung_km" else val

        # If something is missing, return clarification question instead of a result
        if missing:
            first = missing[0]
            question = MISSING_FIELD_QUESTIONS.get(first, f"Könnten Sie mir bitte noch {first} nennen?")
            return JSONResponse(
                status_code=422,
                content={"detail": question, "slots": found}
            )

        # 5) Return structured extraction result
        return ExtractResponse(
            ort=data["ort"],
            zeitraum=data["zeitraum"],
            fahrzeugart=data["fahrzeugart"],
            laufleistung_km=int(data["laufleistung_km"])
        )

    # ─── ERROR HANDLING ──────────────────────────────────────────────────────────
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="Ungültige Antwort vom Sprachmodell.")
    except HTTPException:
        raise
    except Exception as e:
        print("Fehler in extract_slots:", e)
        raise HTTPException(status_code=500, detail="Interner Fehler bei der Slot-Extraktion.")

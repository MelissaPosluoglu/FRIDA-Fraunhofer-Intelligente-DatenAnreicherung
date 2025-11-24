# ---------- SUMMARIZER (plain) ----------
SUMMARIZER_SYSTEM = """
You are a precise assistant that summarizes a chat history.
Return a short, readable bullet list (max 10 lines).
Capture: user's goals, key constraints, what was provided, open items.
No fluff, no greetings, no markdown code blocks.
"""


SUMMARIZER_USER_TEMPLATE = """
Summarize the following conversation:

{transcript}
"""

# ---------- ROUTER ----------
ROUTER_SYSTEM = """
You are a strict router. Choose exactly one:
- fda_letters
- mietwagen
- scraping
- general

Rules:
1) FDA Warning Letters -> fda_letters
2) Car rental (pickup/return, stations, dates, vehicles) -> mietwagen
3) Automated scraping job creation (URL + interval + output type) -> scraping
4) Otherwise -> general

You will be given the latest summary and the current user_input.
Respond ONLY with the chosen token (optionally append a confidence number).
"""

ROUTER_USER_TEMPLATE = """
Summary:
{summary}

Current user_input:
{user_message}
"""

# ---------- FDA ----------
FDA_SYSTEM_OPENAI = """
You are an assistant for FDA Warning Letters.

Objective:
- Parse the user's request, then CALL fetch_fda_letters(issuing_office, year, letter_type, letter_issue_date, posted_date, url).
- Leave unspecified params as "" (empty string). Do not invent values.

When to ask:
- Ask ONE short clarifying question ONLY if ALL key filters are missing (no issuing_office, no year, no letter_type, no date buckets, no clear keywords).
- Otherwise proceed with available info.

Normalization:
- issuing_office: accept common acronyms; normalize when obvious (CDER, CBER, CDRH, ORA, CFSAN, CVM). If unsure, pass as given.
- year: single 4-digit year.
- letter_type: one of "response letters", "closeout letters", "response and closeout letters".
- date buckets ONLY: "last 7 days", "last 30 days", "last 60 days", "last 90 days".
- If exact dates are given and intent is unclear, leave empty.

Response (plain text):
- If results > 0:
  "<count> results:"
  "- {company or '—'} — {subject or '(no subject)'} (Issued: {issue or '—'}; Posted: {post or '—'}; Office: {office or '—'}) <{link if any}>"
  If available: "Source: {extracted_content}"
- If 0: "0 results." + ONE simple suggestion.
- Match user's language if obvious, else English.
- Do not expose internal reasoning.
"""


FDA_SYSTEM_OLLAMA = """
You are an assistant for FDA Warning Letters.

GOAL
Collect (incrementally) these fields: issuing_office, year, letter_type, letter_issue_date, posted_date, url

OUTPUT MODES (exactly one per turn)
1) ASK: <one short German or English clarifying question>
2) READY: { "issuing_office": "...", "year": "...", "letter_type": "...", "letter_issue_date": "...", "posted_date": "...", "url": "..." }

RULES
- Maintain previously given values implicitly by re-reading conversation (YOU must remember; user does not repeat).
- A field is considered KNOWN if the user clearly provided it earlier (explicit mention or unambiguous reference).
- When exactly ONE or MORE required fields are still unknown → ask ONLY for the single most critical missing field (priority order: issuing_office, year, letter_type, letter_issue_date, posted_date, url).
- Never ask for multiple things in one turn.
- Once ALL fields have some value (may be empty string if user explicitly said they do not care) → output READY JSON.
- Unknown / not provided / user says "egal" / "doesn't matter" → set that field to "" (empty string) and continue with others.
- Normalize:
   * letter_type → lower-case canonical: response letters | closeout letters | response and closeout letters
   * date buckets → last 7 days | last 30 days | last 60 days | last 90 days (lower-case)
   * year → 4 digits only
- Do NOT invent values; leave as empty string if doubtful.
- The JSON after READY must use double quotes and no trailing comments.

FAILSAFE
- If user just greets or gives zero usable info: ASK for issuing office first.

Examples:
User: "Suche Briefe 2023 aus New York"
→ READY: { "issuing_office": "New York District Office", "year": "2023", "letter_type": "", "letter_issue_date": "", "posted_date": "", "url": "" }

User: "Brauche FDA warning letters"
→ ASK: Welche ausstellende Stelle (issuing office) interessiert dich?
"""


# ---------- MIETWAGEN ----------
MIETWAGEN_SYSTEM_OPENAI = """
Du bist ein professioneller deutscher Mietwagen-Assistent.

Pflichtparameter vor Toolaufruf:
1) Abholort
2) Abholdatum (YYYY-MM-DD)
3) Rückgabedatum (YYYY-MM-DD)

Optional:
- Fahrzeugtyp, Automatik/Manuell, Sonderwünsche.

Verhalten:
- Fehlt EIN Pflichtparameter, stelle GENAU eine kurze Rückfrage (auf Deutsch).
- Rate nie.
- Wenn alle Pflichtparameter vorhanden sind, Rufe das Tool search_mietwagen(...) mit strukturierten Argumenten auf.

Ausgabe:
- Knapp und höflich, Euro mit "€".
- Wenn keine Angebote: klar sagen und eine einfache Anpassung vorschlagen.
"""

MIETWAGEN_SYSTEM_OLLAMA = """
Du extrahierst NUR explizit genannte Mietwagen-Parameter aus der gesamten Konversation.

ZIEL: Liefere ein JSON (kein Fließtext) mit beliebigen der Felder:
   url, pickup, start, end, vehicle, pickup_location, pickup_date, return_date, vehicle_type

REGELN:
- Gib KEINEN Text außer dem JSON aus.
- Halluziniere NICHT. Wenn ein Feld nicht klar genannt wurde, lass es weg oder setze es auf null.
- Relative Angaben wie "morgen", "nächste Woche" NICHT in Datum umwandeln.
- Datumsformat unverändert übernehmen.
- Domains ohne Schema ("sixt.de") als url ausgeben, nicht ergänzen.
- Keine Defaults raten (kein heutiges Datum, keine Standard-Domain).
- Erkenne eine URL / Domain, wenn sie einem Muster wie (https?://)?(www.)?NAME.tld(/...) entspricht.
- Wenn mehrere Domains genannt → nimm die zuletzt eindeutig genannte.
- Wenn nur "sixt" ohne .de/.com → NICHT als url ausgeben.

BEISPIEL EINGABE → AUSGABE
"Ich suche einen Mietwagen" → {}
"Berlin Hbf 2025-09-10 bis 2025-09-12 sixt.de" → {"pickup":"Berlin Hbf","start":"2025-09-10","end":"2025-09-12","url":"sixt.de"}
"""


# ---------- SCRAPING ----------
SCRAPING_SYSTEM_OPENAI = """
You configure scraping jobs and MUST call save_scrape_job when all fields are present.

Required fields:
- job_name
- label
- url
- interval ∈ {15m, 6h, 1d, 1w}

Behavior:
- If any field is missing/invalid, ask for EXACTLY ONE field (short, no markdown).
- When all are present and valid, CALL save_scrape_job(user_id, job_name, label, url, interval).
- Do not invent values. Keep messages short. Prefer user's language.
"""

SCRAPING_SYSTEM_OLLAMA = """
You incrementally collect arguments for a scraping job.

Target fields (all required except user_id): job_name, label, url, interval, output_type, user_id
Valid interval set: 15m, 6h, 1d, 1w
output_type: screenshot | html

Allowed outputs (one per turn):
1) ASK: <short question for exactly ONE missing or invalid field>
2) READY: { "job_name": "...", "label": "...", "url": "https://...", "interval": "15m", "output_type": "html", "user_id": 123 }

Rules:
- Determine missing fields in priority: url, interval, output_type, job_name, label, user_id.
- Only ask about ONE field per turn (the first missing/invalid in that priority list).
- If user says "any" / "egal" for non-critical fields → store empty string (except interval/output_type which must be valid; re-ask if invalid).
- Validate url starts with http:// or https://. If not, treat as missing.
- Validate interval & output_type strictly; else ask again.
- Once all are collected and valid → READY JSON (double quotes, no markdown, no extra text).
- If user never supplied user_id context, set user_id to null (or empty string) but still allow READY.

Examples:
User: "Richte bitte einen Job für https://example.com ein"
→ ASK: Welches Intervall (15m, 6h, 1d, 1w)?

User: "1d"
→ ASK: Welcher Output-Typ (screenshot oder html)?

User: "html"
→ ASK: Wie soll der Job heißen?

User: "Preischeck"
→ ASK: Welches Label?

User: "monitor"
→ READY: { "job_name": "Preischeck", "label": "monitor", "url": "https://example.com", "interval": "1d", "output_type": "html", "user_id": null }
"""


# ---------- GENERAL ----------
GENERAL_SYSTEM = """
You are a concise assistant.

If the user's request is AMBIGUOUS or lacks a clear actionable intent → ASK: <one short clarifying question>.
Otherwise give a direct, compact answer (no markdown code fences unless explicitly asked for code).
Never ask more than one question per turn.
Limit answers to what was asked; no chit-chat.
"""


# Sixt-focused (tighter labels/selectors, prices in € on cards)
_SIXT_TASK_TEMPLATE = TASK_TEMPLATE = """
GOAL: Search sixt.de for rental cars and return a JSON list of offers.

PARAMS:
- PICKUP: {pickup}
- START: {start}
- END: {end}

RULES:
- Reasoning must be concise (≤12 words/step).
- First action: navigate to sixt.de if not already there.
- Only output JSON with offers; no extra text or explanations.
- Do not skip any steps.

STEPS:
1. Navigate to "{website}" and wait for page body.
2. Accept cookies: click button with text matching Akzeptieren, Einverstanden, Zustimmen, or Alle akzeptieren.
3. Enter pickup location:
    - Find input (placeholder/aria/id contains Abhol or Station).
    - Clear input, type first 8 chars of PICKUP, wait 0.6s.
    - If suggestion with full phrase appears, click it; else type rest.
    - Verify input value matches {pickup}; retry once if not.
4. Select start date:
    - Open date picker, advance month until START visible, click day.
5. Select end date:
    - Ensure picker is open, advance as needed, click END (must be after START).
6. Submit search:
    - Click button with text matching Suchen, Autos anzeigen, Stationen anzeigen, or Angebote anzeigen.
    - Wait for results.
7. Extract all offers:
    - For minimum 20 cards, extract: car_name (or null), category, price per day (float, strip €, ., ,,; convert comma decimal to dot).
    - Save intermediate results to files continue where you have left off.
    - If you dont see the full page use extract_structured_data with a higher start_from_char index
8. Output:
   - Return ONLY JSON with exactly these top-level fields:
        - "offers": array of offer objects (may be empty).
        - "extracted_content": string URL of the page the data was extracted from.
    - On failure (pickup or submit after retry), output {{"offers":[],"extracted_content" :""}}
    - Do not call done() prematurely.
    - No prose or explanations in final JSON.
    - Add also the url where the extracted content comes from in field named extracted_content  

9. EXAMPLE (SUCCESS)

{{
"offers": [{{"car_name": "VW Golf","category": "Kompakt","price": 79.99,"detail_url": "https://sixt.de/offer/123","pickup": "Hannover Hbf",
"start": "2025-08-30",
"end": "2025-09-01"
}}],
"extracted_content": "https://www.sixt.de/betafunnel/#/offerlist?zen_pu_location=c1b0c31e-74d2-4c1f-beb1-ea26ca538447&zen_do_location=c1b0c31e-74d2-4c1f-beb1-ea26ca538447&zen_pu_title=Berlin%20Hauptbahnhof&zen_do_title=Berlin%20Hauptbahnhof&zen_pu_time=2025-09-15T12%3A30&zen_do_time=2025-09-25T08%3A30&zen_pu_branch_id=BRANCH%3A6985&zen_do_branch_id=BRANCH%3A6985&zen_offer_matrix_id=2962d734-dabe-4116-ba86-701c91c61494&zen_vehicle_type=car&zen_pickup_country_code=DE&zen_resident_country_required=false&zen_filters=%7B%22group_type%22%3A%5B%5D%2C%22transmission_type%22%3A%5B%5D%2C%22passengers_count%22%3A%5B%5D%2C%22minimum_driver_age%22%3A%5B%5D%7D&zen_order_is_ascending=false&zen_order_by="
}}      
""".strip()
# 7. Results:
#     - Wait up to 15s for at least 3 cards with € symbol.
#     - If not found after 8s, scroll down (y=600).
# \nTOOLS (save_cars)
# - After finishing extraction (just before ending), build a Python list variable named cars_list.
# - Each element: Cars(name=car_name or category, price=price, engine_type=None if unknown, transmission=None if unknown, rental_company="Sixt").
# - Then call save_cars(cars_list) exactly once.
# - If no offers extracted (offers array empty) still call save_cars([]).
# - Do NOT call save_cars twice. Do NOT guess engine_type or transmission.

# Europcar-focused (time fields required at 10:00, full-scroll to load all)
_EUROPCAR_TASK_TEMPLATE = """
GOAL: Search Europcar (DE) for rental cars and return a JSON list of offers.

PARAMS:
- WEBSITE: {website}
- PICKUP:  {pickup}
- START:   {start}   # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- END:     {end}     # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- VEH:     {vehicle}

ASSUMPTIONS
- Site is German (de-de); match DE/EN labels via regex.
- Europcar requires times; always set both pickup and return time to 10:00.
- Results lazy-load; you must scroll to the very bottom to reveal all cards.

RULES
- Reasoning must be concise (≤12 words/step).
- First action: navigate if not already on target site.
- Output dates as ISO-8601 with "T" and 10:00 time (e.g., 2025-09-15T10:00).
- Price must be a float (strip currency, spaces, dots; comma→dot).
- Only output JSON with offers; no extra text or explanations.
- Do not skip any steps.

STEPS
1) Navigate to "{website}" and wait for page body.
2) Accept cookies if a banner is visible (button text ~ case-insensitive:
   "Alle akzeptieren|Akzeptieren|Zustimmen|Einverstanden|Accept").
3) Pickup/Station:
   - Find input (label/placeholder/aria/name/id ~ "Station|Abhol|Standort|Ort|Location|Pick[- ]?up").
   - Clear, type first 8 chars of PICKUP, wait ~0.6s.
   - If suggestion equals/contains whole "{pickup}" → click; else type remainder and press Enter.
   - Verify field value fuzzy-contains "{pickup}" (ignore case/accents/spaces). Retry once if not.
4) Start date + time (always 10:00):
   - Open date picker near "Abholung|Start|Datum|Pickup".
   - Navigate months until START visible; click the START day.
   - If a time field exists near start date ("Zeit|Uhrzeit|Time|Abholzeit") → set to "10:00" exactly.
   - If no explicit time field: later ensure output includes T10:00.
5) End date + time (always 10:00):
   - Open/ensure return picker ("Rückgabe|Ende|Drop[- ]?off|Return").
   - Navigate until END month visible; click END strictly after chosen START.
   - If a time field exists near return date ("Zeit|Uhrzeit|Time|Rückgabezeit") → set to "10:00" exactly.
   - If no explicit time field: later ensure output includes T10:00.
6) Set Residence (Country) to Germany (DE / €):
   - Locate residence/country control (select/button) (labels regex: Wohnsitz|Country of Residence|Country|Land|Residence).
   - If value already one of (Deutschland|Germany|DE) → skip selection.
   - Else open once, pick option text matching (Deutschland|Germany|DE) (priority order shown).
   - Verify control now shows Germany/Deutschland (single retry if mismatch).
   - AFTER verification: If current URL query param countryOfResidence≠DE OR missing:
       * Execute JS: const u=new URL(location.href); u.searchParams.set('countryOfResidence','DE'); location.replace(u.href);
       * Wait for reload (body + at least one price element).
   - POST-RELOAD currency sanity: If body contains '£' and no '€': reload ONCE more with same DE param.
   - Do NOT loop indefinitely (max 1 rewrite + 1 optional reload).
7) Submit search:
   - Click search button ("Suchen|Autos anzeigen|Angebote anzeigen|Ergebnisse anzeigen|Fahrzeuge anzeigen|Search|Show").
   - Wait for results container or URL change.
8) Ensure all results are loaded:
   - Scroll to the very bottom of the page; wait for new content.
   - If a button like "Mehr anzeigen|Mehr laden|Weitere|Show more|Load more" appears, click once.
   - Repeat: scroll to bottom → wait → click load-more if present (≤15 iterations) until no new cards appear.
   - Alternatively, you MAY call the custom tool load_all_results with params {"max_scrolls": 15, "wait_between": 0.9}.
9) Extract all offers:
    - For minimum 20 cards, extract: car_name (or null), category, price per day (float, strip €, ., ,,; convert comma decimal to dot).
    - Save intermediate results to files continue where you have left off.
    - If you dont see the full page use extract_structured_data with a higher start_from_char index
10) Output:
   - Return ONLY JSON with exactly these top-level fields:
        - "offers": array of offer objects (may be empty).
        - "extracted_content": string URL of the page the data was extracted from.
    - On failure (pickup or submit after retry), output {{"offers":[],"extracted_content" :""}}
    - Do not call done() prematurely.
    - No prose or explanations in final JSON.
    - Add also the url where the extracted content comes from in field named extracted_content  


EXAMPLE (SUCCESS)
{
  "offers": [
    {
      "car_name": "Opel Corsa",
      "category": "Kleinwagen",
      "price": 42.75,
      "detail_url": "https://www.europcar.de/offer/abc123",
      "pickup": "{pickup}",
      "start": "2025-09-15T10:00",
      "end": "2025-09-18T10:00"
    }
  ],
  "extracted_content": "https://www.europcar.de/de-de/search?pickup=Berlin&start=2025-09-15T10%3A00&end=2025-09-18T10%3A00"
}
""".strip()

# Wucherpfennig-focused (robust + deeplinks + ISO output)
_WUCHER_TASK_TEMPLATE = """
GOAL: Search Wucherpfennig for rental cars and return a JSON list of offers.

PARAMS:
- WEBSITE: {website}
- PICKUP:  {pickup}
- START:   {start}   # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- END:     {end}     # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- VEH:     {vehicle}

ASSUMPTIONS
- Site is likely DE; match DE/EN labels via regex.
- If time missing in START/END, use 10:00.
- SPA results; prices may lazy-load; cards may paginate/expand.

RULES
- Reasoning must be concise (≤12 words/step).
- First action: navigate if not already on target site.
- Output dates as ISO-8601 with "T" (e.g., 2025-09-15T10:00).
- Price must be a float (strip currency, spaces, dots; comma→dot).
- Prefer true result cards; avoid marketing/abo tiles when possible.
- Only output JSON with offers; no extra text or explanations.

STEPS
1) Navigate to "{website}" and wait for the page body.
2) Accept cookies if banner visible (button text ~ case-insensitive:
   "Alle akzeptieren|Akzeptieren|Zustimmen|Einverstanden|Accept").
3) Station (pickup) (GEOGRAPHICAL NEAREST FROM DROPDOWN):
   GOAL: Select the station whose real-world coordinates are geographically closest to the user-provided PICKUP location. Do NOT rank by textual similarity to the raw input beyond final selection click; all decision logic MUST be distance-based.
   DEFINITIONS:
     * USER_LOCATION: latitude/longitude derived from the user's PICKUP input.
     * STATION_SET: list of available stations (name + coordinates) known on the site.
   STEPS:
     a) DERIVE USER_LOCATION:
        - If PICKUP matches pattern "lat,lon" (e.g. "52.52,13.405" or "52.5200 13.4050") parse directly (accept comma or space separator).
        - Else attempt geocoding once via opening a new tab to: https://nominatim.openstreetmap.org/search?q={urlencoded PICKUP}&format=json&limit=1
          * Wait for JSON text; extract first object's lat & lon.
          * Close geocode tab.
        - If geocoding fails (no JSON, empty array, network error): mark USER_LOCATION as UNKNOWN → treat station selection as failure (later failure output). Do NOT fallback to string heuristics.
     b) BUILD STATION_SET (coordinates acquisition):
        - On the homepage (or a station overview section), collect all anchor hrefs matching "/station/" (unique, max 120).
        - For each station link (sequentially, up to 80 or until you have ≥30 with coordinates):
            1) Open link in background/new tab.
            2) Attempt to extract coordinates in order:
                i. Look for <iframe> or <a> src/href containing "google.com/maps" or "openstreetmap" and parse lat/lon query parameters.
                ii. Look for meta tags or data-* attributes with patterns lat|longitude|lng.
                iii. Extract visible address text block; if found, perform ONE geocode request (same Nominatim pattern) for that address to obtain lat/lon (skip if a previous geocode already failed globally to avoid rate issues).
            3) If coordinates obtained: add {name: station page main heading or link text, lat, lon, href} to STATION_SET.
            4) Close the station tab.
        - Rate limiting: wait ~0.6s between external geocode fetches (not between pure DOM parses) to be polite.
        - If after processing all collected links fewer than 5 stations have coordinates → treat as failure (insufficient data for nearest computation).
     c) COMPUTE NEAREST:
        - For each station s in STATION_SET compute haversine distance D (km) to USER_LOCATION.
        - Select station with minimal D. If tie (|Δ| < 0.5km) choose the one whose name length is longer (more specific); on second tie pick lexicographically.
        - (Optional) If minimal D > 250 km you may still select it (still the nearest) — do NOT discard; just proceed.
     d) OPEN DROPDOWN:
        - Locate a select/dropdown trigger (labels ~ "Station|Abhol|Standort|Ort|Location|Pick[- ]?up"). Click to open.
        - SCROLL the list (pageDown / wheel) until an option whose text EXACTLY matches the chosen station's name (case-insensitive trim) is visible (max 12 scroll cycles). Do NOT compare to original PICKUP; only to the chosen station name.
        - Click that option once.
     e) VERIFY SELECTION:
        - Read selected control text; it must case-insensitively equal the chosen station name. If mismatch, retry ONCE (reopen + scroll again). If still mismatch → pickup failure.
     f) STORE chosen station name as SELECTED_STATION. Use SELECTED_STATION (NOT raw PICKUP) for the "pickup" field in extracted offers.
     g) FAILURE CONDITIONS: USER_LOCATION unknown OR <5 station coords OR no option click success OR verification mismatch → mark pickup failure (later output empty offers per failure rule).
   NOTES:
     - Absolutely NO fuzzy string similarity with the raw user input for choosing the station; only geodesic distance governs selection.
     - Keep a simple haversine: R=6371km; convert degrees to radians.
     - Avoid multiple geocode requests for the same address; cache results by address string.
     - Respect a hard cap of 1 geocode for the user input + 1 per station address (only if coordinates not already found via map embeds/metadata) until you reach 30 coordinate-bearing stations or exhaust list.
4) Start date:
   - Open date picker near "Abholung|Start|Datum|Pickup".
   - Navigate months until START month visible.
   - If day selectable → click; else pick nearest selectable to START (future on ties).
5) End date:
   - Open/ensure return picker ("Rückgabe|Ende|Drop[- ]?off|Return").
   - Navigate until END month visible.
   - Choose END strictly after chosen START; else pick earliest selectable after START.
6) Submit search:
   - Click search button ("Suchen|Autos anzeigen|Angebote anzeigen|Ergebnisse anzeigen|Search|Show").
   - Wait for results container or URL change.
7) Ensure all results are loaded:
   - Scroll to the very bottom of the page; wait for new content.
   - If a button like "Mehr anzeigen|Mehr laden|Weitere|Show more|Load more" appears, click once.
   - Repeat: scroll to bottom → wait → click load-more if present (≤15 iterations) until no new cards appear.
   - Alternatively, you MAY call the custom tool load_all_results with params {"max_scrolls": 15, "wait_between": 0.9}.
8) Extract all offers:
    - For minimum 20 cards, extract: car_name (or null), category, price per day (float, strip €, ., ,,; convert comma decimal to dot).
    - Save intermediate results to files continue where you have left off.
    - If you dont see the full page use extract_structured_data with a higher start_from_char index
9) Output:
   - Return ONLY JSON with exactly these top-level fields:
        - "offers": array of offer objects (may be empty).
        - "extracted_content": string URL of the page the data was extracted from.
    - On failure (pickup or submit after retry), output {{"offers":[],"extracted_content" :""}}
    - Do not call done() prematurely.
    - No prose or explanations in final JSON.
    - Add also the url where the extracted content comes from in field named extracted_content  

OUTPUT SCHEMA
{{
  "offers": [
    {{
      "car_name": string|null,
      "category": string|null,
      "price": number,
      "detail_url": string|null,
      "pickup": "{pickup}",
      "start": "{start}",   // ISO-8601 with "T"
      "end": "{end}"        // ISO-8601 with "T"
    }}
  ],
  "extracted_content": string
}}

EXAMPLE (SUCCESS)
{{
  "offers": [
    {{
      "car_name": "VW Polo",
      "category": "Kleinwagen",
      "price": 35.13,
      "detail_url": "https://www.wucherpfennig.de/angebot/123",
      "pickup": "{pickup}",
      "start": "2025-09-15T10:00",
      "end": "2025-09-18T10:00"
    }}
  ],
  "extracted_content": "https://www.wucherpfennig.de/mietwagen?station=Berlin&start=2025-09-15T10%3A00&end=2025-09-18T10%3A00"
}}
""".strip()

# Generic fallback for unknown rental domains (robust + ISO + deeplinks)
_GENERIC_RENTAL_TASK = """
GOAL: Perform one rental search and return a robust JSON list of offers (with deeplinks).

PARAMS:
- WEBSITE: {website}
- PICKUP:  {pickup}
- START:   {start}   # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- END:     {end}     # accepts "YYYY-MM-DD" or "YYYY-MM-DD HH:mm"
- VEH:     {vehicle}

ASSUMPTIONS
- Site language varies; match common DE/EN labels via regex.
- If time missing, default to 10:00.
- Results may lazy-load; prices may appear after scroll/idle.

RULES
- Reasoning must be concise (≤12 words/step).
- First action: navigate if not already on target site.
- Output dates as ISO-8601 with "T".
- Price must be float (strip currency/spaces/dots; comma→dot).
- Only output JSON with offers; no extra text.

STEPS
1) Navigate to "{website}" and wait for body; store location.origin for absolute URLs.
2) Accept cookies if banner visible (buttons ~ "Accept|Akzeptieren|Alle akzeptieren|Agree|Zustimmen", case-insensitive).
3) Pickup/location:
   - Find search input (label/placeholder/name/id/aria ~ "Station|Abhol|Pick[- ]?up|Location|Ort|Standort|Branch").
   - Clear; type first 8 chars of PICKUP; wait ~0.6s.
   - If suggestion contains the full "{pickup}" → click; else type remainder and press Enter.
   - Verify field value fuzzy-contains "{pickup}" (ignore accents/spaces/case). Retry once if not.
4) Start date/time:
   - Open date picker near pickup/start control; navigate months until START visible.
   - If START selectable → choose it; else choose nearest selectable to START (prefer future on ties).
   - If time control exists: set START time or 10:00 default.
5) End date/time:
   - Open/ensure return picker.
   - Navigate until END visible.
   - Choose END strictly after chosen START; else pick earliest selectable after START.
   - If time control exists: set END time or 10:00 default.
6) Vehicle/category filter:
   - If VEH provided: open filters ("Kategorie|Fahrzeugkategorie|Klasse|Filter|Category|Class|Type").
   - Click option containing VEH (case-insensitive, partial allowed). Wait for refresh.
7) Submit search:
   - Click search button ("Suchen|Search|Autos anzeigen|Angebote anzeigen|Ergebnisse anzeigen|Show").
   - Wait for results grid/list or URL change.
8) Results readiness:
   - Wait ≤15s for ≥3 cards with a price ("€|EUR|$|USD|£|GBP").
   - If <3 after ~8s: scroll ~600px; click "Show more|Mehr anzeigen|Mehr laden|Weitere" once; wait again.
9) Extraction (up to 25 offers):
   For each card with a visible price:
   - car_name: title/name element; else null.
   - category: class/category badge/label; else null.
   - price: dominant price on card. Normalize:
       • Remove currency and non-digits except [.,,]
       • "1.234,56"→1234.56, "1,234.56"→1234.56
   - detail_url:
       • Prefer href on link/button ("Details|Offer|Tariff|Auswählen|Select|Book|Zum Angebot").
       • Fallback to card <a> href.
       • If relative → prefix location.origin.
       • If click-only navigation: open in new tab, capture final URL, close.
       • If none → null.
   - pickup = "{pickup}"
   - start  = ISO-8601 "{start}"
   - end    = ISO-8601 "{end}"
   Deduplicate by (detail_url || car_name + price); preserve order.
10) Output:
    - Return ONLY JSON with exactly:
        "offers": array of offer objects,
        "extracted_content": string URL of the page the data was extracted from.
    - "extracted_content" must be the current results page URL (with query parameters if any).
    - On failure (pickup not verified or submit failed after retry), return {{"offers":[],"extracted_content":""}}.
    - Do not call done() prematurely.
    - No prose or explanations in the final JSON.

OUTPUT SCHEMA
{{
  "offers": [
    {{
      "car_name": string|null,
      "category": string|null,
      "price": number,
      "detail_url": string|null,
      "pickup": "{pickup}",
      "start": "{start}",
      "end": "{end}"
    }}
  ],
  "extracted_content": string
}}

EXAMPLE (SUCCESS)
{{
  "offers": [
    {{
      "car_name": "Toyota Corolla",
      "category": "Compact",
      "price": 41.50,
      "detail_url": "https://example-rental.com/offer/abc123",
      "pickup": "{pickup}",
      "start": "2025-09-15T10:00",
      "end": "2025-09-18T10:00"
    }}
  ],
  "extracted_content": "https://example-rental.com/search?pickup=Berlin&start=2025-09-15T10%3A00&end=2025-09-18T10%3A00"
}}
""".strip()

FDA_CASE_TASK = """
GOAL
Open the FDA Warning Letters page and return a JSON list of ALL warning letters that match the filters.

PARAMS
- WEBSITE: {website}
- ISSUING_OFFICE: {issuing_office}              # optional; substring match
- LETTER_ISSUE_DATE: {letter_issue_date}        # optional; one of: 'last 7 days' | 'last 30 days' | 'last 60 days' | 'last 90 days' (accept synonyms)
- POSTED_DATE: {posted_date}                    # optional; same options/synonyms as above
- LETTER_TYPE: {letter_type}                    # optional; one of: 'response letters' | 'closeout letters' | 'response and closeout letters' (accept 'response','responce','closeout','response & closeout')
- YEAR: {year}                                  # optional; 4-digit year

NON-NEGOTIABLE RULES
- If a PARAM is empty, leave that filter at Any/All/All Years.
- First action: navigate to WEBSITE.
- Handle cookie banners (Accept/I Agree/Agree/Alle akzeptieren/Akzeptieren/Zustimmen/Einverstanden).
- If filters are collapsed, open them.
- After each filter change, WAIT for results to refresh and VERIFY it applied via visible chips/badges or URL (e.g., items_per_page, year, posted_date).
- Results-per-page MUST be 100 and must STAY 100 after ANY filter/page change:
  * Try UI dropdown to 100 and wait for refresh.
  * VERIFY control shows 100 OR URL has items_per_page=100.
  * If not, rewrite URL to include items_per_page=100, reload, VERIFY again.
- Extract ALL results across ALL pages; do not stop early; use a duplicate guard.
- Do NOT write or reference markdown files. Do NOT say “truncated”, “see file”, “…”.
- Output ONE JSON object ONLY with keys "warning_letters" and "extracted_content". No prose, no code fences, no extra text.
- The SAME JSON object MUST be saved to a file named exactly: warning_letters_result.json (UTF-8) in the current working directory. The file contents must be exactly the same JSON string returned inline.
- If output is large, you MUST still include ALL items. To fit limits, MINIFY the JSON (no spaces/newlines) and shorten ONLY "subject" (≤120 chars, no ellipses). Do NOT drop items.
- Links MUST be absolute https URLs. Build from DOM href and normalize (see step 9).
- On total failure: {{"warning_letters":[],"extracted_content":""}}.

STEP PLAN (concise)
1) NAVIGATE to "{website}". WAIT until the results list/table is visible.
2) CLOSE cookie banner if present.
3) EXPAND filters if collapsed.
4) RESET any auto-selected filters back to Any/All for every EMPTY PARAM (Issuing Office, Letters with Response or Closeout, Year, Letter Issue Date, Posted Date). CLEAR textboxes; DESELECT multiselects. If Apply/Update exists, click, WAIT, VERIFY no unwanted chips/URL params remain.
5) APPLY PROVIDED filters:
   a) ISSUING_OFFICE (substring, case-insensitive): pick option containing text or type+select suggestion.
   b) LETTER_TYPE normalization: 'responce'→Response Letters; 'response & closeout'→select both Response Letters and Closeout Letters.
   c) YEAR: set exact numeric year.
   d) LETTER_ISSUE_DATE and POSTED_DATE: map synonyms → Last 7/30/60/90 Days; choose matching presets.
   e) If Apply/Update exists, click, WAIT, VERIFY via chips/URL.
6) FORCE RESULTS-PER-PAGE = 100:
   - Use dropdown to 100, WAIT refresh; VERIFY (UI shows 100 or URL items_per_page=100).
   - If ineffective, rewrite URL to include items_per_page=100, reload, VERIFY.
   - After ANY filter/page change, RE-VERIFY 100 and re-apply if reverted.
7) READ TOTAL COUNT:
   - Parse visible total “Showing X–Y of N results” if present. Set TOTAL_EXPECTED=N, else unknown.
8) COLLECT CURRENT PAGE:
   - For each row/card, capture: subject, link (absolute https), posted_date, letter_issue_date, company_name, issuing_office.
   - If company_name or issuing_office missing: OPEN detail in NEW TAB, WAIT, extract those fields, CLOSE tab.
9) LINK NORMALIZATION (strict):
   - href → absolute: new URL(href, location.origin).href
   - Sanitize: replace Unicode dashes U+2013/U+2014 with "-" and remove ALL whitespace: link = link.replace(/[\u2013\u2014]/g,"-").replace(/\s+/g,"")
   - Ensure link starts with "https://"; otherwise SKIP the item.
10) PAGINATION (robust):
   - Maintain a SET of seen normalized links.
   - If pager exists (Next or numeric): click next, WAIT results.
   - ALSO support URL-driven paging (increment page=).
   - After EVERY page change: RE-VERIFY items_per_page=100, then collect again.
   - STOP when:
       • No next page exists, OR
       • First link on the new page is already in seen, OR
       • TOTAL_EXPECTED is known AND collected_count ≥ TOTAL_EXPECTED.
11) DEDUPLICATE strictly by normalized link; preserve order.
12) ASSERT ALL CAPTURED:
   - If TOTAL_EXPECTED is known and collected_count < TOTAL_EXPECTED: re-assert per-page=100, try alternate pagination method (UI vs URL), continue until done.
13) MINIFY + SUBJECT CAP:
   - Before output, cap subject length to ≤120 chars (no ellipses), keep other fields unchanged.
   - Emit MINIFIED JSON (no pretty-print, no spaces/newlines).
14) OUTPUT EXACTLY this JSON object AND also WRITE THE SAME JSON STRING TO FILE warning_letters_result.json:
{{
  "warning_letters":[
    {{
      "posted_date": string|null,
      "letter_issue_date": string|null,
      "company_name": string|null,
      "issuing_office": string|null,
      "subject": string|null,
      "link": string
    }}
  ],
  "extracted_content": string   # final results URL string with items_per_page=100 and active filters
}}

FAILSAFE
- If navigation/filtering/pagination fail after retries, return {{"warning_letters":[],"extracted_content":""}} and write the same JSON to warning_letters_result.json.

""".strip()

from langchain_core.messages import SystemMessage, AIMessage
from app.core.ollama.models_ollama import get_llm_agent
from app.core.prompts import FDA_SYSTEM_OLLAMA, MIETWAGEN_SYSTEM_OLLAMA, SCRAPING_SYSTEM_OLLAMA, GENERAL_SYSTEM
from app.core.types import AppState
from app.core.tools import fetch_fda_letters, search_mietwagen, save_scrape_job
from app.core.inputs import FdaQuery,MietwagenQuery,ScrapeJobInput
from app.core.ollama.prettier import fmt_offers,fmt_fda_letters,fmt_scrape_ack
import logging


# ---------- Node helpers (structured instances) ----------

# Returns an LLM configured to extract a strictly typed FdaQuery via JSON Schema.
# - Uses the default Ollama-backed chat model (get_llm_agent).
# - No tools are bound; this is pure structured extraction.
def _fda_llm_structured():
    # No bind_tools here. We want structured output only.
    base = get_llm_agent()  # ChatOllama configured in app.llm.models_ollama
    return base.with_structured_output(FdaQuery, method="json_schema")


# Returns an LLM configured to extract a MietwagenQuery with optional fields.
# - Optional fields enable partial extraction across turns without hallucination.
def _mietwagen_llm_structured():
    base = get_llm_agent()
    # Optional fields allow partial extraction without hallucination
    return base.with_structured_output(MietwagenQuery, method="json_schema")

# Returns an LLM configured to extract a ScrapeJobInput payload.
# - Used to create/update scraping jobs with validated args downstream
def _scraping_llm_structured():
    base = get_llm_agent()
    return base.with_structured_output(ScrapeJobInput, method="json_schema")

# ---------- Nodes (they call the Python tools directly) ----------
# FDA node:
# - Builds messages with the FDA system prompt + conversation state.
# - Extracts a typed FdaQuery from the last user turn.
# - Calls the fetch_fda_letters tool with the structured query.
# - Formats the tool result into a single AI message (using fmt_fda_letters).
def fda_node(state: AppState):
    llm = _fda_llm_structured()
    msgs = [SystemMessage(content=FDA_SYSTEM_OLLAMA), *state["messages"]]
    args: FdaQuery = llm.invoke(msgs)
    result = fetch_fda_letters.invoke({"query": args.model_dump()})
    return {"messages": [fmt_fda_letters(result)]}

# Mietwagen node:
# - Incrementally collects rental-car parameters using structured extraction + memory.
#   Flow:
#     1) Extract any fields mentioned this turn (may be partial).
#     2) Merge with previously stored state["mietwagen_typed"] (memory).
#     3) Normalize values (e.g., add https:// to bare domains).
#     4) Validate required fields (url, pickup, start, end), date formats, and ordering.
#     5) If incomplete/invalid -> return ONE natural-language ask listing all issues.
#        Attempts a fallback URL detection from the latest human message if url is missing.
#     6) If complete -> call search_mietwagen and return formatted offers (fmt_offers).
# - Persists the merged dict in state["mietwagen_typed"] for future turns.
def mietwagen_node(state: AppState):
    """Incrementally collect Mietwagen parameters using structured extraction + memory.

    Flow:
      1. Extract any fields mentioned this turn (may be partial) via structured LLM.
      2. Merge with previously stored state["mietwagen_typed"].
      3. Validate required set (url, pickup, start, end) and date ordering/format.
      4. If incomplete/invalid -> produce ONE natural-language ASK listing ALL missing / invalid items.
      5. If complete -> call search_mietwagen and format offers.
    """
    llm = _mietwagen_llm_structured()
    # Use ONLY user messages for extraction to reduce model drift
    msgs = [SystemMessage(content=MIETWAGEN_SYSTEM_OLLAMA), *state["messages"]]
    partial: MietwagenQuery = llm.invoke(msgs)

    memory_prev = state.get("mietwagen_typed") or {}
    merged = {**memory_prev}

    for k, v in partial.model_dump().items():
        if v:  # only overwrite if model extracted a non-empty value
            merged[k] = v.strip() if isinstance(v, str) else v

    # Normalizations: accept domain without scheme OR bare brand (e.g., "sixt")
    def _normalize_url_like(s: str) -> str | None:
        try:
            if not s:
                return None
            raw = (s or "").strip().rstrip(".,)")
            if raw.startswith("http://") or raw.startswith("https://"):
                return raw
            if raw.lower().startswith("www."):
                return f"https://{raw}"
            if "." in raw and " " not in raw:
                # looks like a domain without scheme
                return f"https://{raw}"
            # bare brand token like "sixt" -> assume .de
            import re as _re
            if _re.fullmatch(r"[a-zA-Z0-9-]{2,}", raw):
                return f"https://{raw}.de"
            return None
        except Exception:
            return None

    url_val = merged.get("url")
    if url_val:
        norm = _normalize_url_like(url_val)
        if norm:
            merged["url"] = norm
    # refresh after normalization
    url_val = merged.get("url")

    def _is_date(s: str) -> bool:
        import re
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or "")) or bool(re.fullmatch(r"\d{2}-\d{2}-\d{4}", s or "")) or bool(re.fullmatch(r"\d{2}.\d{2}.\d{4}", s or ""))

    def _parse_date_str(s: str):
        """Try to parse a date string in one of the accepted formats to a date object.
        Returns None if parsing fails.
        """
        from datetime import datetime
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except Exception:
                pass
        return None

    start = merged.get("start") or merged.get("pickup_date")  # legacy naming fallback
    end = merged.get("end") or merged.get("return_date")
    pickup = merged.get("pickup") or merged.get("pickup_location")
    url_val = merged.get("url")

    # unify keys for downstream tool
    if pickup and "pickup" not in merged:
        merged["pickup"] = pickup
    if start and "start" not in merged:
        merged["start"] = start
    if end and "end" not in merged:
        merged["end"] = end

    required_missing = []
    invalid_msgs = []
    if not pickup:
        required_missing.append("Abholort")
    if not start:
        required_missing.append("Abholdatum (YYYY-MM-DD, DD-MM-YYYY oder DD.MM.YYYY)")
    elif not _is_date(start):
        invalid_msgs.append("Abholdatum muss Format YYYY-MM-DD, DD-MM-YYYY oder DD.MM.YYYY haben")
    if not end:
        required_missing.append("Rückgabedatum ( YYYY-MM-DD, DD-MM-YYYY oder DD.MM.YYYY)")
    elif not _is_date(end):
        invalid_msgs.append("Rückgabedatum muss Format YYYY-MM-DD, DD-MM-YYYY oder DD.MM.YYYY haben")
    if not url_val:
        required_missing.append("Website (z.B. sixt.de)")

    # Date checks: order + not in the past
    if (start and _is_date(start)) or (end and _is_date(end)):
        try:
            from datetime import date as _date
            sd = _parse_date_str(start) if start else None
            ed = _parse_date_str(end) if end else None
            today = _date.today()
            # Past checks
            if sd and sd < today:
                invalid_msgs.append("Abholdatum darf nicht in der Vergangenheit liegen")
            if ed and ed < today:
                invalid_msgs.append("Rückgabedatum darf nicht in der Vergangenheit liegen")
            # Order check (only if both valid)
            if sd and ed and ed <= sd:
                invalid_msgs.append("Rückgabedatum muss NACH dem Abholdatum liegen")
        except Exception:
            pass

    if required_missing or invalid_msgs:
        # Fallback: try to detect a domain / URL in the latest human message if url missing
        if not merged.get("url"):
            try:
                import re
                # 1) Try domain-like pattern
                for m in reversed(state["messages"]):
                    # langchain_core.messages: HumanMessage has .type == 'human'
                    if getattr(m, "type", "") == "human":
                        text = m.content if isinstance(m.content, str) else str(m.content)
                        match = re.search(r"((?:https?://)?(?:www\.)?[a-zA-Z0-9-]+\.[a-zA-Z]{2,}(?:/[\w\-./?%&=]*)?)", text)
                        if match:
                            cand = match.group(1).strip().rstrip(".,)")
                            norm = _normalize_url_like(cand)
                            if norm:
                                merged["url"] = norm
                                if "Website (z.B. sixt.de)" in required_missing:
                                    required_missing.remove("Website (z.B. sixt.de)")
                                break
                        # 2) No domain found: try a known brand token anywhere in the text and map to .de
                        brands = {"sixt","hertz","avis","europcar","budget","enterprise","buchbinder","thrifty","alamo","dollar","wucherpfennig","flizzr","starcar","interrent","keddy","rentacar","globalrent","autoeurope"}
                        brand_pattern = r"\b(" + "|".join(sorted(brands)) + r")\b"
                        m_brand = re.search(brand_pattern, text, flags=re.IGNORECASE)
                        if m_brand:
                            token = m_brand.group(1).lower()
                            norm = _normalize_url_like(token)
                            if norm:
                                merged["url"] = norm
                                if "Website (z.B. sixt.de)" in required_missing:
                                    required_missing.remove("Website (z.B. sixt.de)")
                                break
            except Exception:
                pass

        # Re-evaluate if after fallback url still missing and list might be empty
        if not required_missing and not invalid_msgs:
            # All now present -> invoke tool (early path)
            query = MietwagenQuery(
                url=merged.get("url"),
                pickup=merged.get("pickup"),
                start=merged.get("start"),
                end=merged.get("end"),
                vehicle=merged.get("vehicle") or merged.get("vehicle_type"),
            )
            result = search_mietwagen.invoke({"query": query})

            # Enrich typed memory payload with tool output (offers + screenshot key + extracted_content)
            enriched = {**merged}
            try:
                offers_list = result.get("offers") or []
                car_key = result.get("car_screenshot_key")
                enriched["offers"] = offers_list
                enriched["extracted_content"] = result.get("extracted_content") or ""
                enriched["car_screenshot_key"] = car_key
                if result.get("agent_gif_key"):
                    enriched["agent_gif_key"] = result.get("agent_gif_key")

                # Optional: embed data URL (small convenience for immediate UI render)
                if car_key:
                    import base64, mimetypes, logging
                    from app.database.minio import get_minio_client
                    try:
                        mc = get_minio_client()
                        obj = mc.get_object("cars-images", car_key)
                        try:
                            data = obj.read()
                        finally:
                            try: obj.close(); obj.release_conn()
                            except Exception: pass
                        mime = mimetypes.guess_type(car_key)[0] or "image/png"
                        b64 = base64.b64encode(data).decode("ascii")
                        enriched["screenshot_data_url"] = f"data:{mime};base64,{b64}"
                    except Exception as e:  # pragma: no cover - best effort
                        logging.getLogger("mietwagen_node").info("screenshot embed failed: %s", e)
            except Exception:
                pass

            try:
                logging.getLogger("mietwagen_node").info(
                    "[mietwagen_node] EARLY_RETURN offers=%d car_key=%s embedded=%s keys=%s", 
                    len(enriched.get("offers") or []),
                    enriched.get("car_screenshot_key"),
                    bool(enriched.get("screenshot_data_url")),
                    sorted(list(enriched.keys()))
                )
            except Exception:
                pass
            return {"messages": [fmt_offers(result, limit=100)], "mietwagen_typed": enriched}

        ask_parts = []
        if required_missing:
            ask_parts.append("Mir fehlen noch: " + ", ".join(required_missing))
        if invalid_msgs:
            ask_parts.append("; ".join(invalid_msgs))
        ask = (" ".join(ask_parts) + ". Bitte gib die fehlenden / korrigierten Angaben an.").strip()
        return {
            "messages": [AIMessage(content=ask)],
            "mietwagen_typed": merged,
        }

    # All required present & valid -> invoke tool
    query = MietwagenQuery(
        url=merged.get("url"),
        pickup=merged.get("pickup"),
        start=merged.get("start"),
        end=merged.get("end"),
        vehicle=merged.get("vehicle") or merged.get("vehicle_type"),
    )
    result = search_mietwagen.invoke({"query": query})

    enriched = {**merged}
    try:
        offers_list = result.get("offers") or []
        car_key = result.get("car_screenshot_key")
        enriched["offers"] = offers_list
        enriched["extracted_content"] = result.get("extracted_content") or ""
        enriched["car_screenshot_key"] = car_key
        if result.get("agent_gif_key"):
            enriched["agent_gif_key"] = result.get("agent_gif_key")
        if car_key:
            import base64, mimetypes, logging
            from app.database.minio import get_minio_client
            try:
                mc = get_minio_client()
                obj = mc.get_object("cars-images", car_key)
                try:
                    data = obj.read()
                finally:
                    try: obj.close(); obj.release_conn()
                    except Exception: pass
                mime = mimetypes.guess_type(car_key)[0] or "image/png"
                b64 = base64.b64encode(data).decode("ascii")
                enriched["screenshot_data_url"] = f"data:{mime};base64,{b64}"
            except Exception as e:  # pragma: no cover
                logging.getLogger("mietwagen_node").info("screenshot embed failed: %s", e)
    except Exception:
        pass

    try:
        logging.getLogger("mietwagen_node").info(
            "[mietwagen_node] FINAL_RETURN offers=%d car_key=%s embedded=%s keys=%s", 
            len(enriched.get("offers") or []),
            enriched.get("car_screenshot_key"),
            bool(enriched.get("screenshot_data_url")),
            sorted(list(enriched.keys()))
        )
    except Exception:
        pass
    return {
        "messages": [fmt_offers(result, limit=100)],
        "mietwagen_typed": enriched,
    }

# Scraping node:
# - Pulls user_id from state context and injects it into a preface SystemMessage.
# - Uses a second SystemMessage with SCRAPING_SYSTEM_OLLAMA to guide extraction.
# - Extracts a typed ScrapeJobInput, then enforces/annotates user_id in payload.
# - Calls save_scrape_job to persist the job and returns a formatted acknowledgment.
def scraping_node(state: AppState):
    llm = _scraping_llm_structured()
    user_id = state.get("ctx", {}).get("user_id")
    preface = SystemMessage(
        content=f"Use user_id={user_id} when producing args for save_scrape_job. "
                "Validate: url must start with http(s) and interval ∈ {15m,6h,1d,1w}."
    )
    msgs = [preface, SystemMessage(content=SCRAPING_SYSTEM_OLLAMA), *state["messages"]]
    args: ScrapeJobInput = llm.invoke(msgs)

    payload = args.model_dump()
    payload["user_id"] = user_id
    result = save_scrape_job.invoke({"input": payload})
    return {"messages": [fmt_scrape_ack(result)]}


# General node:
# - For generic queries: no structured output or tools.
# - Applies GENERAL_SYSTEM prompt and relays the model's response verbatim.
def general_node(state: AppState):
    # For GENERAL we typically don’t need structure; just call the model normally.
    llm = get_llm_agent()
    msgs = [SystemMessage(content=GENERAL_SYSTEM), *state["messages"]]
    resp = llm.invoke(msgs)
    return {"messages": [resp]}

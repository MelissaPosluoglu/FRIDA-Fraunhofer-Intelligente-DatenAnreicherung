from langchain_core.messages import SystemMessage, AIMessage
from app.core.ollama.models_ollama import get_llm_agent
from app.core.prompts import (
    FDA_SYSTEM_OLLAMA,
    MIETWAGEN_SYSTEM_OLLAMA,
    SCRAPING_SYSTEM_OLLAMA,
    GENERAL_SYSTEM,
)
from app.core.types import AppState
from app.core.tools import fetch_fda_letters, search_mietwagen, save_scrape_job
from app.core.inputs import FdaQuery, MietwagenQuery, ScrapeJobInput
from app.core.ollama.prettier import (
    _now_ms,
    build_fda_letters_payload,
    build_offers_payload,
    build_scrape_ack_payload,
    fmt_fda_letters_text,
    fmt_offers,
    fmt_scrape_ack_text,
)
import logging


# ---------- Node helpers (structured instances) ----------

def _fda_llm_structured():
    """Return LLM configured to extract a strictly typed FdaQuery via JSON Schema."""
    base = get_llm_agent()
    return base.with_structured_output(FdaQuery, method="json_schema")


def _mietwagen_llm_structured():
    """Return LLM configured to extract a MietwagenQuery with optional fields."""
    base = get_llm_agent()
    return base.with_structured_output(MietwagenQuery, method="json_schema")


def _scraping_llm_structured():
    """Return LLM configured to extract a ScrapeJobInput payload."""
    base = get_llm_agent()
    return base.with_structured_output(ScrapeJobInput, method="json_schema")


# ---------- Nodes (they call the Python tools directly) ----------

def fda_node(state: "AppState"):
    """
    FDA node:
    - Builds messages with the FDA system prompt + conversation state.
    - Extracts a typed FdaQuery from the last user turn.
    - Calls the fetch_fda_letters tool with the structured query.
    - Formats the tool result into a single AI message (role+content) and attaches a UI payload.
    """
    llm = _fda_llm_structured()
    msgs = [SystemMessage(content=FDA_SYSTEM_OLLAMA), *state["messages"]]
    args: FdaQuery = llm.invoke(msgs)

    result = fetch_fda_letters.invoke({"query": args.model_dump()})

    # Text for bubble + structured payload for FE
    text = fmt_fda_letters_text(result)
    fda_payload = build_fda_letters_payload(result)  # must be {type:"fda_letters", total, letters, ...}

    ai_msg = AIMessage(
        content=text,
        additional_kwargs={
            "payload": fda_payload,
            "timestamp": _now_ms(),
        },
    )
    return {"messages": [ai_msg]}


def mietwagen_node(state: AppState):
    """
    Mietwagen node:
    - Incrementally collects rental-car parameters using structured extraction + memory.
      Flow:
        1) Extract any fields mentioned this turn (may be partial).
        2) Merge with previously stored state["mietwagen_typed"] (memory).
        3) Normalize values (e.g., add https:// to bare domains).
        4) Validate required fields (url, pickup, start, end), date formats, and ordering.
        5) If incomplete/invalid -> return ONE natural-language ask listing all issues.
        6) If complete -> call search_mietwagen and return formatted offers (AIMessage) + structured payload.
    - Persists the merged dict in state["mietwagen_typed"] for future turns.
    """
    llm = _mietwagen_llm_structured()
    msgs = [SystemMessage(content=MIETWAGEN_SYSTEM_OLLAMA), *state["messages"]]
    partial: MietwagenQuery = llm.invoke(msgs)

    memory_prev = state.get("mietwagen_typed") or {}
    merged = {**memory_prev}

    # Merge non-empty extractions
    for k, v in partial.model_dump().items():
        if v:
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
    url_val = merged.get("url")  # refresh

    def _is_date(s: str) -> bool:
        import re
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or "")) \
            or bool(re.fullmatch(r"\d{2}-\d{2}-\d{4}", s or "")) \
            or bool(re.fullmatch(r"\d{2}.\d{2}.\d{4}", s or ""))

    def _parse_date_str(s: str):
        """Parse accepted date formats to date; None on failure."""
        from datetime import datetime
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(s, fmt).date()
            except Exception:
                pass
        return None

    start = merged.get("start") or merged.get("pickup_date")
    end = merged.get("end") or merged.get("return_date")
    pickup = merged.get("pickup") or merged.get("pickup_location")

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
            if sd and sd < today:
                invalid_msgs.append("Abholdatum darf nicht in der Vergangenheit liegen")
            if ed and ed < today:
                invalid_msgs.append("Rückgabedatum darf nicht in der Vergangenheit liegen")
            if sd and ed and ed <= sd:
                invalid_msgs.append("Rückgabedatum muss NACH dem Abholdatum liegen")
        except Exception:
            pass

    # If incomplete/invalid -> try fallback URL detection from latest human message
    if required_missing or invalid_msgs:
        if not merged.get("url"):
            try:
                import re
                for m in reversed(state["messages"]):
                    if getattr(m, "type", "") == "human":
                        text = m.content if isinstance(m.content, str) else str(m.content)
                        # domain-like
                        match = re.search(r"((?:https?://)?(?:www\.)?[a-zA-Z0-9-]+\.[a-zA-Z]{2,}(?:/[\w\-./?%&=]*)?)", text)
                        if match:
                            cand = match.group(1).strip().rstrip(".,)")
                            norm = _normalize_url_like(cand)
                            if norm:
                                merged["url"] = norm
                                if "Website (z.B. sixt.de)" in required_missing:
                                    required_missing.remove("Website (z.B. sixt.de)")
                                break
                        # brand token
                        brands = {
                            "sixt", "hertz", "avis", "europcar", "budget", "enterprise", "buchbinder",
                            "thrifty", "alamo", "dollar", "wucherpfennig", "flizzr", "starcar",
                            "interrent", "keddy", "rentacar", "globalrent", "autoeurope"
                        }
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

        # If now complete, take early success path
        if not required_missing and not invalid_msgs:
            query = MietwagenQuery(
                url=merged.get("url"),
                pickup=merged.get("pickup"),
                start=merged.get("start"),
                end=merged.get("end"),
                vehicle=merged.get("vehicle") or merged.get("vehicle_type"),
            )
            result = search_mietwagen.invoke({"query": query})

            # Enrich memory with tool output
            enriched = {**merged}
            try:
                offers_list = result.get("offers") or []
                car_key = result.get("car_screenshot_key")
                enriched["offers"] = offers_list
                enriched["extracted_content"] = result.get("extracted_content") or ""
                enriched["car_screenshot_key"] = car_key
                if result.get("agent_gif_key"):
                    enriched["agent_gif_key"] = result.get("agent_gif_key")

                # Optional: embed data URL for immediate render
                if car_key:
                    import base64, mimetypes
                    from app.database.minio import get_minio_client
                    try:
                        mc = get_minio_client()
                        obj = mc.get_object("cars-images", car_key)
                        try:
                            data = obj.read()
                        finally:
                            try:
                                obj.close()
                                obj.release_conn()
                            except Exception:
                                pass
                        mime = mimetypes.guess_type(car_key)[0] or "image/png"
                        b64 = base64.b64encode(data).decode("ascii")
                        enriched["screenshot_data_url"] = f"data:{mime};base64,{b64}"
                    except Exception as e:  # best-effort
                        logging.getLogger("mietwagen_node").info("screenshot embed failed: %s", e)
            except Exception:
                pass

            try:
                logging.getLogger("mietwagen_node").info(
                    "[mietwagen_node] EARLY_RETURN offers=%d car_key=%s embedded=%s keys=%s",
                    len(enriched.get("offers") or []),
                    enriched.get("car_screenshot_key"),
                    bool(enriched.get("screenshot_data_url")),
                    sorted(list(enriched.keys())),
                )
            except Exception:
                pass

            # Build assistant message (role+content) + payload
            text_msg = fmt_offers(result, limit=100)      # returns AIMessage (we need just its text)
            offers_payload = build_offers_payload(result) # {type:"offers", ...}

            ai_msg = AIMessage(
                content=text_msg.content,
                additional_kwargs={
                    "payload": offers_payload,
                    "timestamp": _now_ms(),
                },
            )
            return {"messages": [ai_msg], "mietwagen_typed": enriched}

        # Still missing/invalid -> ask once for all issues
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
            import base64, mimetypes
            from app.database.minio import get_minio_client
            try:
                mc = get_minio_client()
                obj = mc.get_object("cars-images", car_key)
                try:
                    data = obj.read()
                finally:
                    try:
                        obj.close()
                        obj.release_conn()
                    except Exception:
                        pass
                mime = mimetypes.guess_type(car_key)[0] or "image/png"
                b64 = base64.b64encode(data).decode("ascii")
                enriched["screenshot_data_url"] = f"data:{mime};base64,{b64}"
            except Exception as e:
                logging.getLogger("mietwagen_node").info("screenshot embed failed: %s", e)
    except Exception:
        pass

    try:
        logging.getLogger("mietwagen_node").info(
            "[mietwagen_node] FINAL_RETURN offers=%d car_key=%s embedded=%s keys=%s",
            len(enriched.get("offers") or []),
            enriched.get("car_screenshot_key"),
            bool(enriched.get("screenshot_data_url")),
            sorted(list(enriched.keys())),
        )
    except Exception:
        pass

    # Build assistant message + payload
    text_msg = fmt_offers(result, limit=100)       # AIMessage -> use .content
    offers_payload = build_offers_payload(result)  # {type:"offers", ...}
    ai_msg = AIMessage(
        content=text_msg.content,
        additional_kwargs={
            "payload": offers_payload,
            "timestamp": _now_ms(),
        },
    )
    return {"messages": [ai_msg], "mietwagen_typed": enriched}


def scraping_node(state: "AppState"):
    """
    Scraping node:
    - Pulls user_id from state context and injects it into a preface SystemMessage.
    - Uses SCRAPING_SYSTEM_OLLAMA to guide extraction.
    - Extracts a typed ScrapeJobInput and enforces user_id in payload.
    - Calls save_scrape_job and returns an AIMessage with human text + structured scrape_ack payload.
    """
    llm = _scraping_llm_structured()
    user_id = state.get("ctx", {}).get("user_id")

    preface = SystemMessage(
        content=(
            f"Use user_id={user_id} when producing args for save_scrape_job. "
            "Validate: url must start with http(s) and interval ∈ {15m,6h,1d,1w}."
        )
    )
    msgs = [preface, SystemMessage(content=SCRAPING_SYSTEM_OLLAMA), *state["messages"]]
    args: ScrapeJobInput = llm.invoke(msgs)

    payload = args.model_dump()
    payload["user_id"] = user_id
    result = save_scrape_job.invoke({"input": payload})

    text = fmt_scrape_ack_text(result)              # human-readable ack line
    ack_payload = build_scrape_ack_payload(result)  # must be {type:"scrape_ack", ...}

    ai_msg = AIMessage(
        content=text,
        additional_kwargs={
            "payload": ack_payload,
            "timestamp": _now_ms(),
        },
    )
    return {"messages": [ai_msg]}


def general_node(state: AppState):
    """
    General node:
    - For generic queries: no structured output or tools.
    - Applies GENERAL_SYSTEM prompt and relays the model's response verbatim.
    """
    llm = get_llm_agent()
    msgs = [SystemMessage(content=GENERAL_SYSTEM), *state["messages"]]
    resp = llm.invoke(msgs)  # Already a BaseMessage (e.g., AIMessage)
    return {"messages": [resp]}

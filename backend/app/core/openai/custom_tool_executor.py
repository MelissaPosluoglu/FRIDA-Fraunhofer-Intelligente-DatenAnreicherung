# Custom safe executor:
# - Executes tool calls emitted by the agent.
# - If args are missing/invalid, it returns an AI message that:
#     1) Lists what's missing/invalid
#     2) States the tool could not run
#     3) Asks the user to be more specific in the next query
# - Also emits a typed payload for your UI if you want.

from typing import Dict, Any, List
from browser_use import logger
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from app.core.outputs import (
    FDAAnswer,
    MietwagenAnswer, Offer,
    ScrapeAnswer, ScrapeAck,
    GeneralAnswer
)

def make_safe_tool_node(tools: List[Any]):
    # Fast lookup from tool name to tool instance
    name_to_tool = {t.name: t for t in tools}

    def node(state: Dict[str, Any]) -> Dict[str, Any]:
        messages = state["messages"]
        if not messages or not isinstance(messages[-1], AIMessage):
            # Nothing to do (no AI output or wrong message type)
            return {}

        ai: AIMessage = messages[-1]
        tool_calls = getattr(ai, "tool_calls", None)
        if not tool_calls:
            # Agent did not request any tools
            return {}

        assistant_texts: List[str] = [] # Human-readable lines for the assistant message
        typed_payload: Dict[str, Any] = {} # Machine-readable payload for the UI


        for call in tool_calls:
            tool_name = call.get("name")
            tool_args = call.get("args", {})
            tool = name_to_tool.get(tool_name)

            # Unknown tool name — guide the user rather than failing silently       
            if tool is None:
                msg = (
                    f"Ich konnte `{tool_name}` nicht ausführen, "
                    f"da dieses Tool nicht verfügbar ist. Bitte formuliere die Anfrage konkreter."
                )
                assistant_texts.append(msg)
                typed_payload.setdefault("general_typed", GeneralAnswer(kind="question", question=msg).dict())
                continue

            try:
                # Inject user_id for scraping if missing
                if tool_name == "save_scrape_job" and "user_id" not in tool_args and state.get("ctx"):
                    tool_args["user_id"] = state["ctx"].get("user_id")

                print(tool_args) 

                result = tool.invoke(tool_args)  # Execute tool

                  ## TODO : Refine here for better visuals
                # Domain-specific post-processing + UI payloads
                # ── FDA LETTERS ───────────────────────────────────────────────────
                if tool_name == "fetch_fda_letters":
                    import json
                    from typing import Any, Dict, List
                    from pydantic import BaseModel

                    # normalize result → dict
                    if isinstance(result, BaseModel):
                        payload: Dict[str, Any] = result.model_dump()
                    elif isinstance(result, (str, bytes, bytearray)):
                        try:
                            s = result.decode("utf-8", "ignore") if not isinstance(result, str) else result
                            payload = json.loads(s)
                        except Exception:
                            payload = {"warning_letters": [], "extracted_content": ""}
                    elif isinstance(result, dict):
                        payload = result
                    else:
                        payload = {"warning_letters": [], "extracted_content": ""}

                    # unify rows to plain dicts
                    raw_rows = payload.get("rows") or payload.get("warning_letters") or []
                    print(raw_rows)
                    rows: List[Dict[str, Any]] = []
                    for r in raw_rows:
                        if isinstance(r, BaseModel):
                            rows.append(r.model_dump())
                        elif isinstance(r, dict):
                            rows.append(r)
                        else:
                            # best-effort fallback
                            rows.append({"subject": str(r)})

                    count = payload.get("count") or len(rows)

                    # pass-through for UI
                    typed_payload["fda_typed"] = {
                        "kind": "results",
                        "count": count,
                        "items": rows,
                    }

                    print(typed_payload)
                    # Human-readable summary
                    def _get(d: Dict[str, Any], k: str, default: str = "—") -> str:
                        v = d.get(k)
                        return str(v) if v not in (None, "") else default

                    lines: List[str] = []
                    for r in rows:
                        subj  = _get(r, "subject", "(ohne Betreff)")
                        comp  = _get(r, "company_name")
                        off   = _get(r, "issuing_office")
                        iss   = _get(r, "letter_issue_date")
                        post  = _get(r, "posted_date")
                        linkv = r.get("link")
                        link  = f" <{str(linkv)}>" if linkv else ""
                        lines.append(f"- {comp} — {subj} (Issued: {iss}; Posted: {post}; Office: {off}){link}")

                    src = payload.get("extracted_content") or ""
                    assistant_texts.append(
                        f"{count} Treffer:\n" + ("\n".join(lines) if lines else "—") + (f"\nQuelle: {src}" if src else "")
                    )


                # ── CAR RENTAL (MIETWAGEN) ───────────────────────────────────────
                ## TODO : Refine here for better visuals
                elif tool_name == "search_mietwagen":
                    import json
                    from typing import Any, Dict, List
                    from pydantic import BaseModel, ValidationError
                    import base64, mimetypes
                    from app.database.minio import get_minio_client

                    # Normalize result → dict so we can access top-level fields
                    if isinstance(result, BaseModel):
                        payload: Dict[str, Any] = result.model_dump()
                    elif isinstance(result, (str, bytes, bytearray)):
                        payload = json.loads(result)
                    elif isinstance(result, dict):
                        payload = result
                    else:
                        payload = {"offers": [], "extracted_content": ""}

                    raw_offers = payload.get("offers") or []

                    # Build typed list accepting both BaseModel and dict items
                    offers_typed: List[Offer] = []
                    for o in raw_offers:
                        if isinstance(o, Offer):
                            offers_typed.append(o)
                        elif isinstance(o, BaseModel):
                            try:
                                offers_typed.append(Offer(**o.model_dump()))
                            except ValidationError as e:
                                logger.warning("Skipping invalid offer (model): %s", e)
                        elif isinstance(o, dict):
                            try:
                                offers_typed.append(Offer(**o))
                            except ValidationError as e:
                                logger.warning("Skipping invalid offer (dict): %s", e)
                        else:
                            logger.debug("Skipping non-offer item: %r", type(o))

                    # Store typed payload if needed
                    # Optional screenshot embedding
                    car_key = payload.get("car_screenshot_key") or payload.get("car_screenshot")
                    # Optional agent GIF key (produced by the browser agent run)
                    gif_key = (
                        payload.get("agent_gif_key")
                        or payload.get("agentGifKey")
                        or payload.get("agent_history_gif_key")
                    )
                    data_url = None
                    if car_key:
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
                            data_url = f"data:{mime};base64,{b64}"
                        except Exception:
                            data_url = None

                    typed_payload["mietwagen_typed"] = MietwagenAnswer(
                        kind="offers",
                        offers=offers_typed,
                        car_screenshot_key=car_key,
                        screenshot_data_url=data_url,
                        agent_gif_key=gif_key,
                    ).model_dump()

                    # Debug instrumentation to verify propagation of screenshot key & offers
                    try:
                        logger.info(
                            "[custom_tool_executor] mietwagen_typed car_screenshot_key=%s offers=%d data_url=%s raw_payload_key=%s",
                            car_key,
                            len(offers_typed),
                            bool(data_url),
                            payload.get("car_screenshot_key"),
                        )
                    except Exception:
                        pass

                    # Safeguard: if somehow key missing in typed payload but present in original payload, patch it
                    try:
                        mt = typed_payload.get("mietwagen_typed")
                        raw_key = payload.get("car_screenshot_key")
                        if mt and not mt.get("car_screenshot_key") and raw_key:
                            mt["car_screenshot_key"] = raw_key
                            logger.info(
                                "[custom_tool_executor] injected missing car_screenshot_key=%s into mietwagen_typed",
                                raw_key,
                            )
                        # Also ensure GIF key is present if available from payload
                        raw_gif = (
                            payload.get("agent_gif_key")
                            or payload.get("agentGifKey")
                            or payload.get("agent_history_gif_key")
                        )
                        if mt and raw_gif and not mt.get("agent_gif_key"):
                            mt["agent_gif_key"] = raw_gif
                            logger.info(
                                "[custom_tool_executor] injected missing agent_gif_key=%s into mietwagen_typed",
                                raw_gif,
                            )
                    except Exception:
                        pass

                    # Human-readable list (shows all offers)
                    def _fmt(o: Offer) -> str:
                        name = o.car_name or "(ohne Name)"
                        cat  = o.category or "—"
                        price = f"{o.price:.2f}€"
                        url = f" <{o.detail_url}>" if o.detail_url else ""
                        pickup = o.pickup or "—"
                        start  = o.start  or "—"
                        end    = o.end    or "—"
                        return f"- {name} | {cat} | {price} | {pickup} | {start} → {end}{url}"

                    lines = [_fmt(o) for o in offers_typed]
                    src = payload.get("extracted_content") or ""

                    # Only append a readable source line; omit internal storage keys from human text
                    tail = ("\nQuelle: " + src) if src else ""
                    assistant_texts.append(
                        f"Alle Angebote ({len(lines)}):\n" + "\n".join(lines) + tail
                    )


                 # ── SCRAPING JOB SAVE ────────────────────────────────────────────
                elif tool_name == "save_scrape_job":
                    # Expecting a dict-like result with job metadata
                    job_id = result.get("job_id", "unknown")
                    ack = ScrapeAck(
                        job_id=job_id,
                        job_name=result.get("name"),
                        label=result.get("label"),
                        url=str(result.get("url")),
                        interval=result.get("interval")
                    )
                    # Typed UI payload
                    typed_payload["scraping_typed"] = ScrapeAnswer(kind="ack", ack=ack).dict()
                    # Human-readable confirmation
                    assistant_texts.append(
    f"✅ Job {job_id} erstellt — {(ack.job_name or 'ohne Titel')} | Ziel: {ack.url or '—'} | "
    f"Intervall: {ack.interval or '—'}"
    f"{(f' | Label: {ack.label}' if getattr(ack, 'label', None) else '')}."
)
               
                # ── DEFAULT HANDLER (unknown but valid tool) ─────────────────────
                else:
                    text = f"Tool `{tool_name}` wurde ausgeführt."
                    assistant_texts.append(text)
                    typed_payload.setdefault("general_typed", GeneralAnswer(kind="answer", answer=text).dict())

            except ValidationError as ve:
              # Structured Pydantic validation failures → actionable guidance
                missing = []
                invalid = []
                for err in ve.errors():
                    loc = ".".join(map(str, err.get("loc", [])))
                    msg = err.get("msg", "")
                    typ = err.get("type", "")
                    if "missing" in typ or msg.lower().startswith("field required"):
                        missing.append(loc)
                    else:
                        invalid.append((loc, msg))

                parts = []
                if missing:
                    parts.append("Fehlende Felder: " + ", ".join(f"`{m}`" for m in missing) + ".")
                for field, msg in invalid:
                    parts.append(f"Ungültiger Wert für `{field}` ({msg}).")

                 # Extra hint for intervals (common mistake)
                if tool_name == "save_scrape_job" and ("interval" in missing):
                    parts.append("Beispiel für `interval`: 15m, 6h, 1d, 1w.")

                reason = " ".join(parts) if parts else "Erforderliche Angaben fehlen."
                msg = (
                    f"Ich konnte das Tool `{tool_name}` nicht ausführen: {reason} "
                    f"Bitte formuliere deine nächste Nachricht konkreter und gib die fehlenden Werte an."
                )

                # Domain-specific typed question payload
                if tool_name == "fetch_fda_letters":
                    typed_payload["fda_typed"] = FDAAnswer(kind="question", question=msg).dict()
                elif tool_name == "search_mietwagen":
                    typed_payload["mietwagen_typed"] = MietwagenAnswer(kind="question", question=msg).dict()
                elif tool_name == "save_scrape_job":
                    typed_payload["scraping_typed"] = ScrapeAnswer(kind="question", question=msg).dict()
                else:
                    typed_payload["general_typed"] = GeneralAnswer(kind="question", question=msg).dict()

                assistant_texts.append(msg)

            except Exception as e:
                # Catch-all for runtime errors inside tools
                msg = (
                    f"Ich konnte das Tool `{tool_name}` nicht ausführen: {e}. "
                    f"Bitte sei in deiner nächsten Nachricht konkreter (benötigte Felder/Format)."
                )
                typed_payload.setdefault("general_typed", GeneralAnswer(kind="question", question=msg).dict())
                assistant_texts.append(msg)
        # If nothing was added (shouldn't happen), return no-op
        if not assistant_texts:
            return {}
         # Final response: one AIMessage for humans + typed blocks for the UI
        out: Dict[str, Any] = {"messages": [AIMessage(content="\n".join(assistant_texts).strip())]}
        out.update(typed_payload)
        return out

    return node

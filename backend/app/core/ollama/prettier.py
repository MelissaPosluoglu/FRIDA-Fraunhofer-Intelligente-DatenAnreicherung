# ---------- Pretty printers (plain text, no markdown) ----------
import time
from typing import Any
from langchain_core.messages import AIMessage
from app.core.outputs import ScrapeAck,Offers,FdaLetters


def _now_ms() -> int:
    return int(time.time() * 1000)

def _safe_str(x) -> str:
    return "" if x is None else str(x)

def _ellipsis(s: str, n: int) -> str:
    s = _safe_str(s)
    return s if len(s) <= n else (s[: max(0, n - 1)] + "…")

def _humanize_interval(seconds_or_str: Any) -> str:
    # if already like '15m','6h','1d','1w' -> return as-is
    if isinstance(seconds_or_str, str) and seconds_or_str.strip():
        return seconds_or_str
    try:
        sec = int(seconds_or_str or 0)
    except Exception:
        return "—"
    if sec < 3600:  # minutes
        m = max(1, sec // 60)
        return f"{m}m"
    if sec < 86400:  # hours
        h = max(1, sec // 3600)
        return f"{h}h"
    if sec < 7 * 86400:  # days
        d = max(1, sec // 86400)
        return f"{d}d"
    w = max(1, sec // (7 * 86400))
    return f"{w}w"

# Helper: safely truncate a string to n characters and append a single-character ellipsis (…)
# - Converts None to "".
# - Returns original string if length <= n.
def _ellipsis(s: str, n: int = 120) -> str:
    s = "" if s is None else str(s)
    return s if len(s) <= n else s[: n - 1] + "…"

# Helper: format a numeric value as Euro with 2 decimals (e.g., 12.50€).
# - On any error (non-numeric), returns an em dash "—".
def _euro(v) -> str:
    try:
        return f"{float(v):.2f}€"
    except Exception:
        return "—"

# Helper: humanize a duration given in minutes to the largest clean unit.
# - Prefers weeks (w) if divisible by 10080, then days (d), then hours (h), else minutes (m).
def _humanize_interval(mins: int) -> str:
    m = int(mins or 0)
    if m % 10080 == 0: return f"{m // 10080}w"
    if m % 1440  == 0: return f"{m // 1440}d"
    if m % 60    == 0: return f"{m // 60}h"
    return f"{m}m"

# Formatter: create a one-line acknowledgment message for a saved scraping job.
# - Accepts both "job_name" and "name" for the job title.
# - Prints job_id, name, url, interval (humanized), and optional label.
# - Returns an AIMessage with plain-text content.
def fmt_scrape_ack(result:dict) -> AIMessage:
    job_id = result.get("job_id")
    # akzeptiert sowohl "job_name" als auch "name"
    name   = result.get("job_name") or result.get("name") or "ohne Titel"
    url    = result.get("url")
    label  = result.get("label")
    ival   = _humanize_interval(result.get("interval") or 0)

    line = f"✅ Job {job_id} erstellt — {name} | {url} | Intervall: {ival}."
    if label:
        line += f" | Label: {label}"
    line += f"Für mehr Info , gehe zu Scraping Overview Page."
    line += f"Dort sieht man die Details , wie z.B Screenshot und etc."
    return AIMessage(content=line)

# Formatter: pretty-print a list of rental car offers as plain text.
# - Sorts offers by price ascending (None priced to the end).
# - Limits the printed items (default 10) but shows total available.
# - Each line: name | category | price | pickup | start → end <detail_url?>
# - Appends "Quelle: ..." if extracted_content is present.
# - Returns an AIMessage with plain-text content; if none found, returns a German hint.
def fmt_offers(result: dict, limit: int = 100) -> AIMessage:
    offers = list(result.get("offers"))
    src    = result.get("extracted_content") or ""
    car_key = result.get("car_screenshot_key") or None
    agent_gif_key = result.get("agent_gif_key") or None
    if not offers:
        return AIMessage(content="Keine Angebote gefunden. Passen Sie Ort oder Daten an (z. B. andere Tage).")

    # sort by price asc and cap
    offers.sort(key=lambda o: (o.get("price") is None, float(o.get("price") or 1e12)))
    top = offers[:max(1, limit)]

    lines = [f"Angebote ({len(offers)} gesamt, zeige {len(top)}):"]
    for o in top:
        name = _ellipsis(o.get("car_name") or "—", 50)
        cat  = o.get("category") or "—"
        price= _euro(o.get("price"))
        pickup = o.get("pickup") or "—"
        start  = o.get("start") or "—"
        end    = o.get("end") or "—"
        url    = o.get("detail_url")
        url_s  = f" <{url}>" if url else ""
        lines.append(f"- {name} | {cat} | {price} | {pickup} | {start} → {end}{url_s}")

    if src:
        lines.append(f"Quelle: {src}")
    return AIMessage(content="\n".join(lines))

# Formatter: pretty-print FDA warning letters as plain text.
# - Accepts "warning_letters" or "rows" in the result payload.
# - Each line: company — subject (Issued: ...; Posted: ...; Office: ...)<link?>
# - Appends "Source: ..." if extracted_content is present.
# - Returns an AIMessage; if empty, advises adjusting date filters.
def fmt_fda_letters(result: dict) -> AIMessage:
    rows = list(result.get("warning_letters") or result.get("rows") or [])
    src  = result.get("extracted_content") or ""
    if not rows:
        return AIMessage(content="0 results. Try a different year or adjust the date bucket (e.g., last 30 days).")

    lines = [f"{len(rows)} results:"]
    for r in rows:
        company = _ellipsis(r.get("company_name") or "—", 60)
        subject = _ellipsis(r.get("subject") or "(no subject)", 80)
        issued  = r.get("letter_issue_date") or "—"
        posted  = r.get("posted_date") or "—"
        office  = r.get("issuing_office") or "—"
        link    = r.get("link")
        link_s  = f" <{link}>" if link else ""
        lines.append(f"- {company} — {subject} (Issued: {issued}; Posted: {posted}; Office: {office}){link_s}")

    if src:
        lines.append(f"Source: {src}")
    return AIMessage(content="\n".join(lines))

def fmt_offers_payload(result: dict) -> dict:
    offers = result.get("offers") or []
    src    = result.get("extracted_content") or ""
    total  = len(offers)
    data = {
        "type": "offers",
        "total": total,
        "shown": total,  # or whatever limit you apply
        "source": src or None,
        "offers": [
            {
                "carName": o.get("car_name") or "—",
                "category": o.get("category") or "—",
                "price":    o.get("price_fmt") or o.get("price") or "—",  # if you have formatted
                "pickup":   o.get("pickup") or "—",
                "start":    o.get("start") or "—",
                "end":      o.get("end") or "—",
                "url":      o.get("detail_url") or None,
            } for o in offers
        ],
    }
    # Keep human text for logs / legacy UIs:
    text_msg = fmt_offers(result, limit=100)  # your existing function -> AIMessage
    return {
        "sender": "assistant",
        "text": text_msg.content,   # legacy human-readable string
        "payload": data,            # <-- new structured block
        # keep these you already send:
        "car_screenshot_key": result.get("car_screenshot_key"),
        "agent_gif_key": result.get("agent_gif_key"),
        "screenshot_data_url": result.get("screenshot_data_url"),
        "timestamp": int(time.time()*1000),
    }


def fmt_fda_letters_text(result: dict) -> str:
    rows = list(result.get("warning_letters") or result.get("rows") or [])
    src = result.get("extracted_content") or ""
    if not rows:
        return "0 results. Try a different year or adjust the date bucket (e.g., last 30 days)."

    lines = [f"{len(rows)} results:"]
    for r in rows:
        company = _ellipsis(r.get("company_name") or "—", 60)
        subject = _ellipsis(r.get("subject") or "(no subject)", 80)
        issued = r.get("letter_issue_date") or "—"
        posted = r.get("posted_date") or "—"
        office = r.get("issuing_office") or "—"
        link = r.get("link")
        link_s = f" <{link}>" if link else ""
        lines.append(f"- {company} — {subject} (Issued: {issued}; Posted: {posted}; Office: {office}){link_s}")

    if src:
        lines.append(f"Source: {src}")
    return "\n".join(lines)

def build_fda_letters_payload(result: dict) -> dict:
    rows = list(result.get("warning_letters") or result.get("rows") or [])
    src = result.get("extracted_content") or None
    letters = []
    for r in rows:
        letters.append({
            "companyName": r.get("company_name") or "—",
            "subject": r.get("subject") or "(no subject)",
            "letterIssueDate": r.get("letter_issue_date") or "—",
            "postedDate": r.get("posted_date") or "—",
            "issuingOffice": r.get("issuing_office") or "—",
            "link": r.get("link"),
        })
    return {
        "type": "fda_letters",
        "total": len(letters),   # <- FE expects "total"
        "source": src,
        "letters": letters,      # <- FE expects "letters"
    }


def fmt_scrape_ack_text(result: dict) -> str:
    job_id = result.get("job_id")
    name = result.get("job_name") or result.get("name") or "ohne Titel"
    url = result.get("url") or "—"
    label = result.get("label")
    ival = _humanize_interval(result.get("interval") or 0)

    line = f"✅ Job {job_id} erstellt — {name} | {url} | Intervall: {ival}."
    if label:
        line += f" | Label: {label}"
    line += " Für mehr Info, gehe zur Scraping Overview Page. Dort sieht man die Details (Screenshot, etc.)."
    return line

def build_scrape_ack_payload(result: dict) -> dict:
    return {
        "type": "scrape_ack",
        "jobId": result.get("job_id"),
        "name": result.get("job_name") or result.get("name") or "ohne Titel",
        "url": result.get("url"),
        "label": result.get("label"),
        "interval": _humanize_interval(result.get("interval") or 0),  # human
        "interval_raw": result.get("interval"),  # keep raw if you want
    }

def build_offers_payload(result: dict) -> dict:
    offers = list(result.get("offers") or [])
    src = result.get("extracted_content") or None
    payload = {
        "type": "offers",
        "total": len(offers),
        "shown": len(offers),
        "source": src,
        "offers": [],
    }
    for o in offers:
        payload["offers"].append(
            {
                "carName": o.get("car_name") or "—",
                "category": o.get("category") or "—",
                "price": _safe_str(o.get("price_fmt") or o.get("price") or "—"),
                "pickup": o.get("pickup") or "—",
                "start": o.get("start") or "—",
                "end": o.get("end") or "—",
                "url": o.get("detail_url"),
            }
        )
    return payload
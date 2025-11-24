# backend/app/services/scraper.py

from pathlib import Path
import re
import sys
from datetime import datetime
from typing import Any, Dict
import os

from playwright.sync_api import sync_playwright, TimeoutError as PWTimeoutError
from bs4 import BeautifulSoup
import spacy

from fastapi.responses import JSONResponse

from app.database.minio import upload_to_minio
from app.database.postgres import save_scrape_result_to_db
from app.models.job_model import Job
from app.schemas.dropdown_options import DropdownField, DropdownOption, AllDropdowns

# Windows: ensure Playwright uses the Proactor event loop
if sys.platform.startswith("win"):
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())

# Load spaCy model once at import time (kept minimal for speed/memory)
nlp = spacy.load("en_core_web_sm")

# Base navigation timeout (ms); can be overridden via env for slow VPN endpoints
BASE_NAV_TIMEOUT = int(os.getenv("SCRAPER_NAV_TIMEOUT", "30000"))  # original default
MAX_NAV_TIMEOUT = int(os.getenv("SCRAPER_MAX_NAV_TIMEOUT", "90000"))  # upper bound


def _robust_goto(page, url: str, label: str = "page", attempts: int = 3):
    """Attempt to navigate to URL with progressive strategies to reduce hard failures.

    Strategies per attempt:
      1) wait_until='domcontentloaded' (fast usable DOM) timeout = BASE_NAV_TIMEOUT
      2) wait_until='commit' (just HTTP response start) timeout = BASE_NAV_TIMEOUT * 1.5
         then best-effort wait_for_load_state('load', 5s)
      3) New page (in case of stuck page / service worker), longest timeout capped by MAX_NAV_TIMEOUT

    Raises last exception if all attempts fail.
    """
    last_exc = None
    for attempt in range(1, attempts + 1):
        try:
            print(f"[{label}] DEBUG robust_goto attempt {attempt}/{attempts} -> {url}")
        except Exception:
            pass
        try:
            if attempt == 1:
                page.goto(url, wait_until="domcontentloaded", timeout=BASE_NAV_TIMEOUT)
            elif attempt == 2:
                t = min(int(BASE_NAV_TIMEOUT * 1.5), MAX_NAV_TIMEOUT)
                page.goto(url, wait_until="commit", timeout=t)
                # Try to let late resources settle (ignore errors)
                try:
                    page.wait_for_load_state("load", timeout=5000)
                except Exception:
                    pass
            else:
                # Fresh page in same context to bypass potential stuck state
                try:
                    new_page = page.context.new_page()
                except Exception:
                    raise last_exc or RuntimeError("Unable to create new page for retry")
                try:
                    page.close()
                except Exception:
                    pass
                page = new_page
                t = min(int(BASE_NAV_TIMEOUT * 2), MAX_NAV_TIMEOUT)
                page.goto(url, wait_until="domcontentloaded", timeout=t)

            # Basic sanity: ensure some HTML was received
            html = page.content()
            if not html or len(html) < 80:
                # Give network a short extra grace period if very small
                page.wait_for_timeout(1000)
                html = page.content()
                if not html or len(html) < 80:
                    raise RuntimeError("HTML response too short after navigation")
            if attempt > 1:
                print(f"[{label}] Navigation erfolgreich nach Retry {attempt}/{attempts}.")
            return page
        except Exception as e:  # includes PWTimeoutError
            last_exc = e
            print(f"[{label}] Navigation Versuch {attempt}/{attempts} fehlgeschlagen: {e}")
            if attempt == attempts:
                raise
            # Brief backoff before next attempt
            try:
                page.wait_for_timeout(800)
            except Exception:
                pass
    # Should never hit here
    raise last_exc or RuntimeError("Unbekannter Navigationsfehler")


def _safe_slug(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_")
    return slug or "job"


def _is_eur_lex(url: str) -> bool:
    return "eur-lex.europa.eu" in (url or "").lower()


def _try_click_simple_cookie_banners(page) -> None:
    """Best-effort close of common EU consent banners; ignore failures."""
    for sel in [
        "#onetrust-accept-btn-handler",
        "button:has-text('Accept all')",
        "button:has-text('Accept')",
        "button[aria-label='Accept']",
    ]:
        try:
            page.locator(sel).first.click(timeout=1200)
            break
        except Exception:
            pass


def _robust_prepare_for_capture(page) -> None:
    """Stabilize layout before screenshot: wait briefly, remove smooth scroll, etc."""
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        # Not fatal; many sites never fully idle
        pass

    try:
        page.evaluate(
            """() => {
              document.body.style.scrollBehavior = 'auto';
              document.body.style.caretColor = 'transparent';
            }"""
        )
    except Exception:
        pass

    _try_click_simple_cookie_banners(page)


def _force_eager_load_images(page) -> None:
    """Best-effort: ensure all images (lazy or not) are loaded before screenshot.

    Strategy:
      - Flip <img loading="lazy"> to "eager" and move data-src/srcset into src/srcset when empty
      - Incrementally scroll through the page to trigger IntersectionObserver lazy-loaders
      - Prefetch CSS background-image URLs
      - Await HTMLImageElement.decode() and naturalWidth>0 with a short overall budget
    """
    try:
        # Speed up scroll-triggered loads and reduce jank
        try:
            page.evaluate("""
                () => {
                  document.body.style.scrollBehavior = 'auto';
                }
            """)
        except Exception:
            pass

        # Pass 1: normalize lazy attributes and kick off requests
        page.evaluate("""
            () => {
              const imgs = Array.from(document.images);
              for (const img of imgs) {
                try {
                  // Request high-quality source where applicable
                  img.loading = 'eager';
                  const ds = img.getAttribute('data-src');
                  if (ds && !img.src) img.src = ds;
                  const dss = img.getAttribute('data-srcset');
                  if (dss && !img.srcset) img.srcset = dss;
                  const lz = img.getAttribute('lazy') || img.getAttribute('data-lazy');
                  if (lz && !img.src && ds) img.src = ds;
                } catch (e) { /* ignore */ }
              }

              // Proactively expand any collapsed containers that hide images
              for (const el of Array.from(document.querySelectorAll('[style*="display: none"], [hidden], .hidden'))){
                try { el.removeAttribute('hidden'); el.style.display = 'block'; } catch(e){}
              }
            }
        """)

        # Pass 2: scroll down in increments to trigger IO-based lazy loaders
        try:
            page.evaluate("window.scrollTo(0, 0)")
        except Exception:
            pass
        # Determine total height robustly
        total = 0
        try:
            total = page.evaluate("document.documentElement.scrollHeight || document.body.scrollHeight || 0") or 0
        except Exception:
            total = 0
        step = 600
        if total and total > 0:
            pos = 0
            # Limit number of steps to avoid endless scroll pages exploding
            max_steps = min(60, int((total // step) + 3))
            for i in range(max_steps):
                try:
                    page.evaluate("(y) => window.scrollTo(0, y)", pos)
                except Exception:
                    pass
                try:
                    page.wait_for_timeout(250)
                except Exception:
                    pass
                pos += step
            # Return to top to capture headers if needed
            try:
                page.evaluate("window.scrollTo(0, 0)")
            except Exception:
                pass

        # Pass 3: prefetch background images referenced via CSS
        try:
            page.evaluate("""
                async () => {
                  const urls = [];
                  for (const el of Array.from(document.querySelectorAll('*'))){
                    const bg = getComputedStyle(el).backgroundImage;
                    if (!bg || bg === 'none') continue;
                    const matches = bg.match(/url\(([^)]+)\)/g) || [];
                    for (const m of matches){
                      const u = m.replace(/^url\(["']?/, '').replace(/["']?\)$/, '');
                      if (u && !urls.includes(u)) urls.push(u);
                    }
                  }
                  await Promise.all(urls.map(u => fetch(u).catch(() => null)));
                }
            """)
        except Exception:
            pass

        # Pass 4: wait for all <img> decode() and naturalWidth>0 with a short budget
        try:
            page.evaluate("""
                async () => {
                  const imgs = Array.from(document.images);
                  // Try decode() first to await readiness
                  await Promise.all(imgs.map(img => img.decode().catch(() => null)));
                  const start = performance.now();
                  while (performance.now() - start < 8000) {
                    const pending = imgs.filter(img => !img.complete || !img.naturalWidth);
                    if (pending.length === 0) break;
                    await new Promise(r => setTimeout(r, 150));
                  }
                }
            """)
        except Exception:
            pass

        # Brief network idle to settle late requests
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass
    except Exception:
        # Non-fatal; continue even if eager loading fails
        pass


def _prefer_content_locator(page):
    """Return a locator for the main content area if present."""
    loc = page.locator("main, #content, article, .document, .content-area").first
    try:
        # This doesn’t wait on count; just returns a locator.
        return loc
    except Exception:
        return None


def _should_avoid_fullpage(page, url: str) -> bool:
    """Heuristic: avoid full-page capture for extremely tall pages or special domains."""
    if _is_eur_lex(url):
        return True
    try:
        total = page.evaluate("document.documentElement.scrollHeight")
        # Very tall pages blow up Chrome’s raster memory; keep conservative threshold
        return bool(total and total > 15000)
    except Exception:
        # If we can’t measure, play it safe and avoid fullpage
        return True


def _capture_screenshot_png(page, url: str) -> bytes:
    """
    Prefer element screenshot if we can find a main/content container.
    Avoid full_page for giant pages (eur-lex, huge scrollHeight).
    Fallback to viewport screenshot.
    """
    _robust_prepare_for_capture(page)
    # Ensure all images (esp. lazy-loaded ones) are visible in the capture
    _force_eager_load_images(page)

    avoid_fullpage = _should_avoid_fullpage(page, url)

    # 1) Try dedicated content container (usually smaller than the whole page)
    try:
        main = _prefer_content_locator(page)
        if main and main.count() > 0:
            return main.screenshot(type="png", timeout=15000)
    except Exception:
        pass

    # 2) If we believe the page is reasonable, attempt full_page
    if not avoid_fullpage:
        try:
            return page.screenshot(full_page=True, type="png", timeout=20000)
        except Exception:
            # Fall through to viewport
            pass

    # 3) Final fallback: viewport-only
    return page.screenshot(full_page=False, type="png", timeout=15000)


def _safe_slug(name: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("_")
    return slug or "job"


def _is_eur_lex(url: str) -> bool:
    return "eur-lex.europa.eu" in (url or "").lower()


def _try_click_simple_cookie_banners(page) -> None:
    """Best-effort close of common EU consent banners; ignore failures."""
    for sel in [
        "#onetrust-accept-btn-handler",
        "button:has-text('Accept all')",
        "button:has-text('Accept')",
        "button[aria-label='Accept']",
    ]:
        try:
            page.locator(sel).first.click(timeout=1200)
            break
        except Exception:
            pass


def _robust_prepare_for_capture(page) -> None:
    """Stabilize layout before screenshot: wait briefly, remove smooth scroll, etc."""
    try:
        page.wait_for_load_state("networkidle", timeout=15000)
    except Exception:
        # Not fatal; many sites never fully idle
        pass

    try:
        page.evaluate(
            """() => {
              document.body.style.scrollBehavior = 'auto';
              document.body.style.caretColor = 'transparent';
            }"""
        )
    except Exception:
        pass

    _try_click_simple_cookie_banners(page)


def _prefer_content_locator(page):
    """Return a locator for the main content area if present."""
    loc = page.locator("main, #content, article, .document, .content-area").first
    try:
        # This doesn’t wait on count; just returns a locator.
        return loc
    except Exception:
        return None


def _should_avoid_fullpage(page, url: str) -> bool:
    """Heuristic: avoid full-page capture for extremely tall pages or special domains."""
    if _is_eur_lex(url):
        return True
    try:
        total = page.evaluate("document.documentElement.scrollHeight")
        # Very tall pages blow up Chrome’s raster memory; keep conservative threshold
        return bool(total and total > 15000)
    except Exception:
        # If we can’t measure, play it safe and avoid fullpage
        return True


def _capture_screenshot_png(page, url: str) -> bytes:
    """
    Prefer element screenshot if we can find a main/content container.
    Avoid full_page for giant pages (eur-lex, huge scrollHeight).
    Fallback to viewport screenshot.
    """
    _robust_prepare_for_capture(page)

    avoid_fullpage = _should_avoid_fullpage(page, url)

    # 1) Try dedicated content container (usually smaller than the whole page)
    try:
        main = _prefer_content_locator(page)
        if main and main.count() > 0:
            return main.screenshot(type="png", timeout=15000)
    except Exception:
        pass

    # 2) If we believe the page is reasonable, attempt full_page
    if not avoid_fullpage:
        try:
            return page.screenshot(full_page=True, type="png", timeout=20000)
        except Exception:
            # Fall through to viewport
            pass

    # 3) Final fallback: viewport-only
    return page.screenshot(full_page=False, type="png", timeout=15000)


def run_scraping_job(job: Job) -> Any:
    """
    Execute a single scraping job and return the DB object that was saved.

    Flow:
      1) Launch a headless Chromium via Playwright with robust flags
      2) Navigate to the URL and wait for network to be idle
      3) Prefer element/viewport screenshot over full-page for huge pages
      4) Upload screenshot bytes to MinIO
      5) Parse HTML to plain text, extract entities (spaCy)
      6) Persist result in Postgres and return the stored object
    """
    try:
        print(f"[{job.name}] Scraping gestartet für URL: {job.url}")

        with sync_playwright() as pw:
            browser = pw.chromium.launch(
                headless=True,
                args=[
                    # Prefer increasing Docker shm: --shm-size=1g
                    # If you cannot, consider adding "--disable-dev-shm-usage"
                    "--no-sandbox",  # required in many containerized envs
                    "--disable-gpu",  # harmless in headless; avoids some raster paths
                    "--disable-background-timer-throttling",
                    "--disable-renderer-backgrounding",
                    "--disable-backgrounding-occluded-windows",
                ],
            )

            context = browser.new_context(
                viewport={"width": 1366, "height": 900},
                device_scale_factor=1,
                accept_downloads=False,
                java_script_enabled=True,
                bypass_csp=True,
                ignore_https_errors=True,
                user_agent=(
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
                ),
            )
            page = context.new_page()

            try:
                print(f"[{job.name}] DEBUG Timeouts BASE_NAV_TIMEOUT={BASE_NAV_TIMEOUT} MAX_NAV_TIMEOUT={MAX_NAV_TIMEOUT}")
            except Exception:
                pass

            # Robust navigation (handles slow VPN endpoints / transient stalls)
            page = _robust_goto(page, job.url, label=job.name)
            # Attempt network idle but don't fail hard
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except Exception:
                pass

            html = page.content()
            if not html or len(html) < 100:
                raise RuntimeError("Geladener HTML-Inhalt ist zu kurz oder leer.")

            # Capture a robust PNG screenshot
            try:
                img_bytes = _capture_screenshot_png(page, job.url)
            except Exception as e:
                # Re-raise with a concise message: the scheduler stores only the summary
                raise RuntimeError(f"Screenshot fehlgeschlagen: {e}") from e

            # Build a safe filename for the screenshot
            slug = _safe_slug(job.name)
            ts = datetime.utcnow().strftime("%Y%m%d%H%M%S")
            screenshot_file = f"{slug}_{ts}.png"

            # Upload screenshot bytes to MinIO
            upload_to_minio(
                bucket_name="webscraper-screenshots",
                object_name=screenshot_file,
                data=img_bytes,
                content_type="image/png",
            )

            # Extract plain text and simple NER entities from the HTML
            soup = BeautifulSoup(html, "html.parser")
            text = soup.get_text(separator="\n", strip=True)
            doc = nlp(text)
            entities = [(ent.text, ent.label_) for ent in doc.ents]

            # Prefer <title> as human-readable title; fallback to URL
            title_tag = soup.find("title")
            title = title_tag.text.strip() if title_tag else job.url

            # Build the record to persist
            entry: Dict[str, Any] = {
                "url": job.url,
                "label": job.label,
                "title": title,
                "content": text,
                "entities": entities,
                "screenshot": screenshot_file,  # PNG we just uploaded
                "scraped_at": datetime.utcnow(),  # use now rather than job.created_at
                "html_file": html,               # raw HTML if your schema expects it
                "job_name": job.name,
                "job_id": job.id,
            }

            # Save to Postgres; return the stored ORM object
            result_obj = save_scrape_result_to_db(entry, job)
            print(f"[{job.name}] Scraping abgeschlossen und gespeichert.")

            # Graceful close (context manager would handle this anyway)
            try:
                context.close()
                browser.close()
            except Exception:
                pass

            return result_obj

    except (PWTimeoutError, RuntimeError) as e:
        # Expected operational errors (timeouts, validation)
        print(f"[{job.name}] Fehler während Scraping: {e}")
        raise
    except Exception as e:
        # Catch-all for unexpected failures
        print(f"[{job.name}] Unerwarteter Fehler: {e}")
        raise


def scraping_with_dynamic_filters(filters: Any) -> JSONResponse:
    """
    Scrape the FDA Warning Letters page applying dynamic dropdown filters.
    """
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()

            _robust_goto(
                page,
                "https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/"
                "compliance-actions-and-activities/warning-letters",
                label="WarningLetters",
            )

            # Apply filters if present
            for attr in [
                "issuing_office",
                "letter_issue_range",
                "letter_type",
                "change_date_range",
                "letter_issue_year",
            ]:
                val = getattr(filters, attr, None)
                if val:
                    selector = {
                        "issuing_office": "input#edit-search-api-fulltext-issuing-office",
                        "letter_issue_range": "select#edit-field-letter-issue-datetime",
                        "letter_type": "select#lcds-datatable-filter--letter",
                        "change_date_range": "select#edit-field-change-date-2",
                        "letter_issue_year": "select#field_letter_issue_datetime_2",
                    }[attr]
                    page.wait_for_selector(selector, timeout=5000)
                    if selector.startswith("select"):
                        page.select_option(selector, val)
                    else:
                        page.fill(selector, val)

            # Submit/filter
            page.keyboard.press("Enter")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(1500)

            # Ensure table is present; show 100 rows per page
            page.wait_for_selector("div#datatable_wrapper", timeout=10000)
            page.select_option("select[name='datatable_length']", "100")
            page.wait_for_timeout(2000)

            # Iterate all pages and accumulate <tbody> rows
            full_html = ""
            head = page.inner_html("table#datatable thead")
            while True:
                body = page.inner_html("table#datatable tbody")
                full_html += body
                try:
                    nxt = page.query_selector("li#datatable_next:not(.disabled)")
                    if nxt:
                        nxt.click()
                        page.wait_for_timeout(1500)
                    else:
                        break
                except Exception:
                    break

        table_html = f"<table><thead>{head}</thead><tbody>{full_html}</tbody></table>"
        return JSONResponse(
            {
                "status": "success",
                "entry_count": full_html.count("<tr"),
                "html": table_html,
            }
        )

    except Exception as e:
        print("Scraping mit dynamischen Filtern fehlgeschlagen:", e)
        raise


def extract_dropdowns_from_fda_page(url: str) -> AllDropdowns:
    """
    Extract all <select> dropdowns from an FDA page and return them as AllDropdowns.
    """
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            _robust_goto(page, url, label="DropdownExtract")

            dropdowns = []
            for sel in page.query_selector_all("select"):
                sel_id = sel.get_attribute("id") or sel.get_attribute("name") or "unknown"
                opts = []
                for opt in sel.query_selector_all("option"):
                    val = opt.get_attribute("value") or ""
                    if val:
                        opts.append(DropdownOption(label=opt.inner_text().strip(), value=val))
                dropdowns.append(DropdownField(field_name=sel_id, select_id=sel_id, options=opts))

        return AllDropdowns(dropdowns=dropdowns)

    except Exception as e:
        print("Dropdown-Extraktion fehlgeschlagen:", e)
        raise

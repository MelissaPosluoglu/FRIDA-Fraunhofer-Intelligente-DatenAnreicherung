# --- imports you already have ---
import io
import logging
import pathlib
import tempfile
import subprocess
import os
import sys
from time import strftime
from jsonschema import ValidationError
from langchain.tools import tool
from pydantic import BaseModel, Field, HttpUrl
from datetime import datetime
from app.database.postgres import engine
from sqlmodel import Session as SQLSession
from app.models.job_model import Job
from app.services.webscraper import run_scraping_job
from app.config import settings

# --- new imports for browser_use + helpers ---
import asyncio, json, re, threading, os
from typing import Optional, Dict, Any, List, Type
from urllib.parse import urljoin, urlparse
from browser_use import BrowserProfile, BrowserSession, Tools
from browser_use.agent.views import ActionResult

from app.core.outputs import Offers,FdaLetter,FdaLetters
from app.core.inputs import FdaQuery,FDA_BASE_URL,MietwagenQuery,ScrapeJobInput

from app.core.prompts import FDA_CASE_TASK,_SIXT_TASK_TEMPLATE,_WUCHER_TASK_TEMPLATE,_GENERIC_RENTAL_TASK, _EUROPCAR_TASK_TEMPLATE
import json
from app.core.openai.models_openai import get_llm_agent
from app.utils.scheduler_utils import timed_run
from app.database.minio import upload_to_minio
from app.routes.media import BUCKET

# Convert interval string (e.g. "15m", "6h") to minutes
def _to_minutes(s: str) -> int:
    n, u = int(s[:-1]), s[-1]
    return n if u=="m" else n*60 if u=="h" else n*60*24 if u=="d" else n*60*24*7

# Persist a scraping job in the database and run it immediately
@tool
def save_scrape_job(input: ScrapeJobInput) -> dict:
    """Persist a scraping job and return its ID (plus echo of inputs)."""
    with SQLSession(engine) as session:
        mins = _to_minutes(input.interval)
        job = Job(
            name=input.job_name, label=input.label,
            url=input.url, interval_minutes=mins,
            user_id=input.user_id, created_at=datetime.utcnow()
        )
        session.add(job); session.commit(); session.refresh(job)
        timed_run(job.id)
        result =  {
            "job_id": str(job.id), "name": job.name, "label": job.label,
            "interval": job.interval_minutes, "url": job.url
        }

        print(result)
        return result

# ========= shared async runner + JSON helpers =========
def _run_coro_blocking(coro_func, *args, **kwargs):
    """
    Run an async coroutine from sync contexts (even if another loop is running).
    Always pass a coroutine function, not a coroutine object, to avoid 'cannot reuse already awaited coroutine'.
    Usage: _run_coro_blocking(some_async_func, arg1, arg2, ...)
    """
    def fresh_coro():
        return coro_func(*args, **kwargs)
    try:
        return asyncio.run(fresh_coro())
    except RuntimeError:
        # Fallback: create thread with new event loop
        result_box: Dict[str, Any] = {}
        def _t():
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                result_box["v"] = loop.run_until_complete(fresh_coro())
            finally:
                loop.close()
        th = threading.Thread(target=_t, daemon=True)
        th.start(); th.join()
        return result_box.get("v")

# Parse string to float price (handles dot/comma formats)
def _as_float_price(s: str) -> Optional[float]:
    if s is None:
        return None
    # keep digits, comma, dot
    m = re.search(r"[\d\.\,]+", str(s))
    if not m:
        return None
    raw = m.group(0)
    # If comma present and dot present, assume dot thousands, comma decimal
    if "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".")
    else:
        # If only comma, treat as decimal
        raw = raw.replace(",", ".")
    try:
        return float(raw)
    except Exception:
        return None

# Logger setup
logger = logging.getLogger("browser_use_agent")
logger.setLevel(logging.INFO)
if not logger.handlers:
    _h = logging.StreamHandler()
    _h.setFormatter(logging.Formatter("[%(levelname)s] %(asctime)s %(message)s"))
    logger.addHandler(_h)

# Write log files into ./logs directory
def _write_logfile(prefix: str, content) -> str:
    p = pathlib.Path("./logs")
    p.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d-%H%M%S")
    fpath = p / f"{prefix}-{ts}.log"
    try:
        with open(fpath, "w", encoding="utf-8") as f:
            if isinstance(content, (dict, list)):
                json.dump(content, f, ensure_ascii=False, indent=2)
            else:
                f.write(str(content))
    except Exception as e:
        logger.warning("Failed to write log %s: %s", fpath, e)
    return str(fpath)


# your version with ChatOpenAI kept as-is, just instrumented
async def _run_browser_task(task: str, use_case: str, website: str | None = None) -> dict:
    import aiohttp
    from browser_use import Agent
    from browser_use.llm import ChatOpenAI, ChatAzureOpenAI
    from playwright.async_api import Browser, Page, async_playwright

    logger.info("browser_use task started")
    _write_logfile("browser_use-task", task)

    # Global Playwright browser instance - shared between custom actions
    playwright_browser: Browser | None = None
    playwright_page: Page | None = None
    chrome_process = None

    class PlaywrightScreenshotAction(BaseModel):
        """Parameters for Playwright screenshot action."""

        filename: str = Field(default='playwright_screenshot.png', description='Filename for screenshot')
        quality: int | None = Field(default=None, description='JPEG quality (1-100), only for .jpg/.jpeg files')

    def pick_schema(use_case: str) -> Type[BaseModel]:
        if use_case == "mietwagen":
            return Offers
        elif use_case == "warning_letters":
            return FdaLetters
        raise ValueError(f"Unknown use_case: {use_case}")
    
    async def start_chrome_with_debug_port(port: int | None = None):
        """
        Start Chrome with remote debugging enabled.
        Returns the Chrome process.
        """
        # Create temporary directory for Chrome user data
        user_data_dir = tempfile.mkdtemp(prefix='chrome_cdp_')

        # Chrome launch command
        chrome_paths = [
            '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',  # macOS
            '/usr/bin/google-chrome',  # Linux
            '/usr/bin/chromium-browser',  # Linux Chromium
            'chrome',  # Windows/PATH
            'chromium',  # Generic
        ]

        chrome_exe = None
        for path in chrome_paths:
            if os.path.exists(path) or path in ['chrome', 'chromium']:
                try:
                    # Test if executable works
                    test_proc = await asyncio.create_subprocess_exec(
                        path, '--version', stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
                    )
                    await test_proc.wait()
                    chrome_exe = path
                    break
                except Exception:
                    continue

        if not chrome_exe:
            raise RuntimeError('❌ Chrome not found. Please install Chrome or Chromium.')

        # Chrome command arguments (Docker-friendly)
        cmd = [
            chrome_exe,
            f'--remote-debugging-port={port or 0}',
            '--remote-debugging-address=127.0.0.1',
            f'--user-data-dir={user_data_dir}',
            '--no-first-run',
            '--no-default-browser-check',
            '--disable-extensions',
            '--headless=new',
            '--no-sandbox',
            '--disable-gpu',
            '--disable-dev-shm-usage',
            '--lang=de-DE,de',
            '--remote-allow-origins=*',
            '--window-size=1920,1080',
            'about:blank',  # Start with blank page
        ]

        # Start Chrome process
        process = await asyncio.create_subprocess_exec(*cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        # Wait for Chrome to start and discover the debugging port via DevToolsActivePort
        discovered_port: int | None = None
        devtools_port_file = os.path.join(user_data_dir, 'DevToolsActivePort')
        for _ in range(60):  # up to ~60s
            try:
                if os.path.exists(devtools_port_file):
                    with open(devtools_port_file, 'r', encoding='utf-8') as f:
                        lines = f.read().strip().splitlines()
                        if lines:
                            discovered_port = int(lines[0])
                            break
            except Exception:
                pass
            await asyncio.sleep(1)

        # Verify CDP endpoint responds
        cdp_ready = False
        if discovered_port:
            version_url = f'http://127.0.0.1:{discovered_port}/json/version'
            for _ in range(30):
                try:
                    async with aiohttp.ClientSession() as session:
                        async with session.get(
                            version_url, timeout=aiohttp.ClientTimeout(total=1)
                        ) as response:
                            if response.status == 200:
                                cdp_ready = True
                                break
                except Exception:
                    pass
                await asyncio.sleep(1)

        if not cdp_ready:
            try:
                if process.returncode is None:
                    process.terminate()
            except Exception:
                pass
            raise RuntimeError('❌ Chrome failed to start with CDP')

        return process, discovered_port or (port or 9222)
    
    async def connect_playwright_to_cdp(cdp_url: str):
        """
        Connect Playwright to the same Chrome instance Browser-Use is using.
        This enables custom actions to use Playwright functions.
        """
        nonlocal playwright_browser, playwright_page

        playwright = await async_playwright().start()
        playwright_browser = await playwright.chromium.connect_over_cdp(cdp_url)

        # Get or create a page
        if playwright_browser and playwright_browser.contexts and playwright_browser.contexts[0].pages:
            playwright_page = playwright_browser.contexts[0].pages[0]
        elif playwright_browser:
            context = await playwright_browser.new_context()
            playwright_page = await context.new_page()

    async def _force_eager_load_images_async(page):
        """Ensure lazy-loaded images and CSS background images are fetched before screenshot."""
        try:
            # Remove smooth scroll for speed
            try:
                await page.evaluate("() => { document.body.style.scrollBehavior = 'auto'; }")
            except Exception:
                pass

            # Normalize lazy attributes, kick off requests
            await page.evaluate(
                """
                () => {
                  const imgs = Array.from(document.images);
                  for (const img of imgs) {
                    try {
                      img.loading = 'eager';
                      const ds = img.getAttribute('data-src');
                      if (ds && !img.src) img.src = ds;
                      const dss = img.getAttribute('data-srcset');
                      if (dss && !img.srcset) img.srcset = dss;
                    } catch (e) {}
                  }
                }
                """
            )

            # Scroll in steps to trigger IO-based loaders
            try:
                await page.evaluate("window.scrollTo(0,0)")
            except Exception:
                pass
            try:
                total = await page.evaluate("document.documentElement.scrollHeight || document.body.scrollHeight || 0")
            except Exception:
                total = 0
            step = 700
            if total and total > 0:
                pos = 0
                max_steps = min(60, int((total // step) + 3))
                for _ in range(max_steps):
                    try:
                        await page.evaluate("(y) => window.scrollTo(0, y)", pos)
                    except Exception:
                        pass
                    await asyncio.sleep(0.2)
                    pos += step
                try:
                    await page.evaluate("window.scrollTo(0,0)")
                except Exception:
                    pass

            # Prefetch CSS background images
            try:
                await page.evaluate(
                    """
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
                    """
                )
            except Exception:
                pass

            # Await decode() readiness and naturalWidth>0
            try:
                await page.evaluate(
                    """
                    async () => {
                      const imgs = Array.from(document.images);
                      await Promise.all(imgs.map(img => img.decode().catch(() => null)));
                      const start = performance.now();
                      while (performance.now() - start < 8000) {
                        const pending = imgs.filter(img => !img.complete || !img.naturalWidth);
                        if (pending.length === 0) break;
                        await new Promise(r => setTimeout(r, 150));
                      }
                    }
                    """
                )
            except Exception:
                pass

            # Brief idle
            try:
                await page.wait_for_load_state('networkidle', timeout=5000)
            except Exception:
                pass
        except Exception:
            pass

    
    OutputSchema: Type[BaseModel] = pick_schema(use_case)

    # Sanity guard: must be a subclass of pydantic.BaseModel
    assert issubclass(OutputSchema, BaseModel), "OutputSchema must be a Pydantic BaseModel class"

    # Browser profile
    profile = BrowserProfile(
        chromium_sandbox=False,
        headless=True,
        window_size={'width': 1920, 'height': 1080},  # Set window size
        viewport={'width': 1920, 'height': 1080},      # Set viewport size
        default_navigation_timeout=60_000,
        # optional; helps in some Docker setups
        keep_alive=False,
        chromium_args=["--disable-dev-shm-usage"]
    )

    # Try to start external Chrome with CDP; if this fails, fall back to internal session
    try:
        chrome_process, discovered_port = await start_chrome_with_debug_port()
        # Force IPv4 loopback to avoid ::1 resolution issues inside containers
        cdp_url = f"http://127.0.0.1:{discovered_port}"
        await connect_playwright_to_cdp(cdp_url)
        session = BrowserSession(browser_profile=profile, cdp_url=cdp_url)
    except Exception as e:
        logger.warning("CDP Chrome startup/connect failed, falling back to internal BrowserSession: %s", e)
        cdp_url = None
        session = BrowserSession(browser_profile=profile)

    # Register tools for agent
    tools = Tools()

    @tools.action(description='Save cars to file')
    def save_cars(cars: list[Cars]) -> str:
        with open('cars.json', 'w') as f:
            json.dump(cars, f)
        return f'Saved {len(cars)} cars to file'
    
    @tools.registry.action(
        "Take a screenshot using Playwright's screenshot capabilities with high quality and precision.",
        param_model=PlaywrightScreenshotAction,
    )
    async def playwright_screenshot(params: PlaywrightScreenshotAction, browser_session: BrowserSession):
        """
        Custom action that uses Playwright's advanced screenshot features.
        """
        try:
            if not playwright_page:
                return ActionResult(error='Playwright not connected. Run setup first.')
            # Generate a unique identifier for this screenshot (UUID + timestamp for ordering)
            import uuid, time
            uid = uuid.uuid4().hex
            ts = time.strftime('%Y%m%d-%H%M%S')

            # Normalize / infer extension
            base_filename = params.filename or 'playwright_screenshot.png'
            base_filename = base_filename.strip() or 'playwright_screenshot.png'
            root, ext = os.path.splitext(base_filename)
            if not ext:
                ext = '.png'
            ext_lower = ext.lower()

            # Decide content type
            if ext_lower in ('.jpg', '.jpeg'):
                content_type = 'image/jpeg'
            elif ext_lower == '.webp':
                content_type = 'image/webp'
            else:
                content_type = 'image/png'

            # Build unique object name (now stored at bucket root, no nested session path)
            unique_object_name = f"{ts}-{uid}{ext_lower}"
            screenshots_dir = '/code/app/screenshots'
            os.makedirs(screenshots_dir, exist_ok=True)
            target_path = os.path.join(screenshots_dir, f"{ts}-{uid}{ext_lower}")

            # Build screenshot kwargs
            screenshot_kwargs = { 'full_page': True }
            # Only write to disk if we want a local copy (we do: for potential debugging)
            screenshot_kwargs['path'] = target_path
            # Add quality only for JPEG
            if params.quality is not None and ext_lower in ('.jpg', '.jpeg'):
                try:
                    q = int(params.quality)
                    if 0 <= q <= 100:
                        screenshot_kwargs['quality'] = q
                except Exception:
                    pass

            # Make sure images are loaded before capture
            try:
                await _force_eager_load_images_async(playwright_page)
            except Exception:
                pass

            # Capture screenshot (returns bytes if no path given, but we supply path so capture again for bytes)
            await playwright_page.screenshot(**screenshot_kwargs)
            # Re-capture raw bytes without path for upload (avoids re-reading file if needed)
            img_bytes = await playwright_page.screenshot(full_page=True, type='jpeg' if content_type=='image/jpeg' else 'png')

            # Upload to MinIO from memory (preferred)
            upload_to_minio(
                bucket_name=BUCKET,  # reuse existing media bucket
                object_name=unique_object_name,
                data=io.BytesIO(img_bytes),
                content_type=content_type,
            )
            try:
                logger.info("Screenshot uploaded to bucket=%s key=%s (size=%d bytes)", BUCKET, unique_object_name, len(img_bytes))
            except Exception:
                pass

            success_msg = f"✅ Screenshot captured & stored (key={unique_object_name})"
            return ActionResult(
                extracted_content=success_msg,
                include_in_memory=True,
                long_term_memory=f'Screenshot key: {unique_object_name}',
                metadata={"car_screenshot_key": unique_object_name},
            )

        except Exception as e:
            error_msg = f'❌ Playwright screenshot failed: {str(e)}'
            return ActionResult(error=error_msg)


    class LoadAllResultsParams(BaseModel):
        max_scrolls: int = Field(10, description="Max number of additional scroll attempts")
        wait_between: float = Field(0.8, description="Seconds to wait after each scroll or click")

    @tools.registry.action(
        "Ensure all lazy-loaded rental car result cards are loaded (scroll & 'mehr anzeigen' buttons).",
        param_model=LoadAllResultsParams,
    )
    async def load_all_results(params: LoadAllResultsParams, browser_session: BrowserSession):
        if not playwright_page:
            return ActionResult(error='Playwright not connected.')
        try:
            page = playwright_page
            loaded_selector_candidates = [
                "div[class*='car']",
                "div[data-testid*='car']",
                "[class*='result']",
            ]
            load_more_selectors = [
                "button:has-text('Mehr anzeigen')",
                "button:has-text('Mehr laden')",
                "button:has-text('Weitere')",
                "button:has-text('Show more')",
                "button:has-text('Load more')",
            ]
            last_count = -1
            same_count_streak = 0
            for attempt in range(params.max_scrolls):
                # Try clicking any visible load more buttons first
                clicked = False
                for sel in load_more_selectors:
                    btns = await page.locator(sel).all() if hasattr(page.locator(sel), 'all') else []
                    for b in btns:
                        try:
                            if await b.is_visible():
                                await b.click()
                                clicked = True
                        except Exception:
                            pass
                if clicked:
                    await asyncio.sleep(params.wait_between)
                # Scroll to bottom
                try:
                    await page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                except Exception:
                    pass
                await asyncio.sleep(params.wait_between)
                # Count cards
                count = 0
                for sel in loaded_selector_candidates:
                    try:
                        count = max(count, await page.locator(sel).count())
                    except Exception:
                        pass
                if count == last_count:
                    same_count_streak += 1
                else:
                    same_count_streak = 0
                last_count = count
                # Stop if no growth in 2 consecutive loops
                if same_count_streak >= 2:
                    break
            return ActionResult(extracted_content=f"Loaded {last_count} cards", include_in_memory=True)
        except Exception as e:
            return ActionResult(error=f"load_all_results failed: {e}")


    agent = Agent(
        task=task,
        # llm=ChatOpenAI(
        #     model=settings.MODEL_BROWSER_USE,
        #     api_key=settings.OPENAI_API_KEY,
        #     temperature=0.1
        # ),
        llm = ChatAzureOpenAI(
            model="o3-2025-04-16",
            api_key="3a6a21aab5694b298040508ce15b2e6e",
            azure_endpoint="https://fhgenie-api-iao-aikido.openai.azure.com/",
            temperature=0.1,
        ),
        generate_gif = True,
        use_vision=True,
        tools=tools,
        browser_session=session,
        output_model_schema=OutputSchema,
    )

    try:
        result = await agent.run(
            
        )
        logger.info("browser_use run finished (type=%s)", type(result).__name__)
        _write_logfile("browser_use-result-raw", repr(result))

        final = result.final_result()
        print(final)

        if not final:
            # Even if no final, we may still have generated a GIF; try to upload best-effort
            agent_gif_key = None
            try:
                gif_path = getattr(result, "history_gif_path", None) or getattr(result, "agent_history_gif_path", None)
                if not gif_path:
                    # common default name in CWD
                    cand = pathlib.Path("agent_history.gif")
                    if cand.exists():
                        gif_path = str(cand)
                if gif_path and os.path.exists(gif_path):
                    # create a unique key and upload
                    import uuid, time
                    uid = uuid.uuid4().hex
                    ts = time.strftime('%Y%m%d-%H%M%S')
                    agent_gif_key = f"{ts}-{uid}.gif"
                    with open(gif_path, "rb") as fh:
                        upload_to_minio(
                            bucket_name=BUCKET,
                            object_name=agent_gif_key,
                            data=io.BytesIO(fh.read()),
                            content_type='image/gif',
                        )
            except Exception:
                agent_gif_key = None
            return {"offers": [], "extracted_content": "", "car_screenshot_key": None, "agent_gif_key": agent_gif_key}

        # Parse into dict
        parsed = Offers.model_validate_json(final).model_dump()

        # Get screenshot key from last ActionResult.metadata
        car_key = None
        agent_gif_key = None
        try:
            # Debug: enumerate action results
            try:
                for idx, ar in enumerate(result.action_results()):
                    try:
                        logger.info("action_result[%d] meta=%s extracted=%s error=%s", idx, getattr(ar, 'metadata', None), getattr(ar, 'extracted_content', None), getattr(ar, 'error', None))
                    except Exception:
                        pass
            except Exception:
                pass
            for ar in reversed(result.action_results()):
                if ar.metadata and "car_screenshot_key" in ar.metadata:
                    car_key = ar.metadata["car_screenshot_key"]
                    break
        except Exception:
            pass

        # Try to locate and upload agent_history.gif created by the agent
        try:
            gif_path = getattr(result, "history_gif_path", None) or getattr(result, "agent_history_gif_path", None)
            if not gif_path:
                cand = pathlib.Path("agent_history.gif")
                if cand.exists():
                    gif_path = str(cand)
            if gif_path and os.path.exists(gif_path):
                import uuid, time
                uid = uuid.uuid4().hex
                ts = time.strftime('%Y%m%d-%H%M%S')
                agent_gif_key = f"{ts}-{uid}.gif"
                with open(gif_path, "rb") as fh:
                    upload_to_minio(
                        bucket_name=BUCKET,
                        object_name=agent_gif_key,
                        data=io.BytesIO(fh.read()),
                        content_type='image/gif',
                    )
                try:
                    logger.info("Uploaded agent GIF to bucket=%s key=%s", BUCKET, agent_gif_key)
                except Exception:
                    pass
        except Exception:
            agent_gif_key = None

        # Fallback parse: sometimes tools print the key in text but don't set metadata
        if not car_key:
            try:
                for ar in reversed(result.action_results()):
                    text_bits = []
                    try:
                        if getattr(ar, "extracted_content", None):
                            text_bits.append(str(ar.extracted_content))
                    except Exception:
                        pass
                    try:
                        if getattr(ar, "long_term_memory", None):
                            text_bits.append(str(ar.long_term_memory))
                    except Exception:
                        pass
                    blob = " \n ".join([t for t in text_bits if t])
                    if not blob:
                        continue
                    m = re.search(r"(?:Screenshot[-\s]?key|key)\s*[:=]\s*([A-Za-z0-9._/\-]+\.(?:png|jpe?g|webp))", blob, re.IGNORECASE)
                    if m:
                        car_key = m.group(1).strip()
                        logger.info("Parsed screenshot key from action text: %s", car_key)
                        break
            except Exception:
                pass

        # Fallback: if the agent skipped the screenshot tool, try to capture one here (best-effort) using the current page
        if not car_key and playwright_page:
            try:
                import uuid, time
                uid = uuid.uuid4().hex
                ts = time.strftime('%Y%m%d-%H%M%S')
                unique_object_name = f"{ts}-{uid}.png"
                try:
                    await _force_eager_load_images_async(playwright_page)
                except Exception:
                    pass
                img_bytes = await playwright_page.screenshot(full_page=True)
                upload_to_minio(
                    bucket_name=BUCKET,
                    object_name=unique_object_name,
                    data=io.BytesIO(img_bytes),
                    content_type='image/png',
                )
                car_key = unique_object_name
                logger.info("Fallback screenshot captured & uploaded key=%s", car_key)
            except Exception as e:
                logger.warning("Fallback screenshot attempt (current page) failed: %s", e)

        # Final fallback: launch a fresh headless browser to screenshot the extracted URL if we still have no key
        if not car_key:
            try:
                target_url = (parsed.get("extracted_content") or website or "").strip()
                if target_url:
                    from playwright.async_api import async_playwright
                    import uuid, time
                    uid = uuid.uuid4().hex
                    ts = time.strftime('%Y%m%d-%H%M%S')
                    unique_object_name = f"{ts}-{uid}.png"
                    pw = await async_playwright().start()
                    browser2 = await pw.chromium.launch(headless=True, args=["--disable-dev-shm-usage", "--no-sandbox", "--remote-allow-origins=*"])
                    try:
                        context2 = await browser2.new_context(viewport={"width": 1920, "height": 1080})
                        page2 = await context2.new_page()
                        try:
                            await page2.goto(target_url, timeout=60_000, wait_until="domcontentloaded")
                        except Exception:
                            # Best-effort wait if domcontentloaded fails fast
                            try:
                                await page2.goto(target_url, timeout=60_000)
                            except Exception:
                                pass
                        try:
                            await page2.wait_for_timeout(1500)
                        except Exception:
                            pass
                        # Ensure images loaded before capture
                        try:
                            # inline lightweight version to avoid cross-context reference
                            await page2.evaluate("() => { document.body.style.scrollBehavior='auto'; }")
                            await page2.evaluate("() => { for (const img of Array.from(document.images)) { try { img.loading='eager'; const ds=img.getAttribute('data-src'); if (ds && !img.src) img.src=ds; const dss=img.getAttribute('data-srcset'); if (dss && !img.srcset) img.srcset=dss; } catch(e){} } }")
                            total = await page2.evaluate("document.documentElement.scrollHeight || document.body.scrollHeight || 0")
                            step = 700
                            pos = 0
                            max_steps = min(60, int((total // step) + 3)) if total else 0
                            for _ in range(max_steps):
                                try:
                                    await page2.evaluate("(y) => window.scrollTo(0, y)", pos)
                                except Exception:
                                    pass
                                await asyncio.sleep(0.2)
                                pos += step
                            try:
                                await page2.evaluate("window.scrollTo(0,0)")
                            except Exception:
                                pass
                            await page2.evaluate("""
                                async () => {
                                  const imgs = Array.from(document.images);
                                  await Promise.all(imgs.map(img => img.decode().catch(()=>null)));
                                }
                            """)
                            try:
                                await page2.wait_for_load_state('networkidle', timeout=5000)
                            except Exception:
                                pass
                        except Exception:
                            pass
                        img_bytes = await page2.screenshot(full_page=True)
                        upload_to_minio(
                            bucket_name=BUCKET,
                            object_name=unique_object_name,
                            data=io.BytesIO(img_bytes),
                            content_type='image/png',
                        )
                        car_key = unique_object_name
                        logger.info("Final fallback screenshot captured & uploaded key=%s (url=%s)", car_key, target_url)
                    finally:
                        try:
                            await browser2.close()
                        except Exception:
                            pass
                        try:
                            await pw.stop()
                        except Exception:
                            pass
            except Exception as e:
                logger.warning("Final fallback screenshot attempt failed: %s", e)

        parsed["car_screenshot_key"] = car_key
        if agent_gif_key:
            parsed["agent_gif_key"] = agent_gif_key

        try:
            logger.info("post-parse assignment car_screenshot_key=%s (from metadata) offers=%s extracted=%s", car_key, len(parsed.get('offers') or []), parsed.get('extracted_content'))
        except Exception:
            pass

        _write_logfile("browser_use-result-parsed", parsed)
        return parsed

    except (ValidationError, json.JSONDecodeError, ValueError, TypeError) as e:
        logger.exception("browser_use task error: %s", e)
        _write_logfile("browser_use-error", repr(e))
        # contract-compliant failure shapes
        if use_case == "mietwagen":
            return {"offers": [], "extracted_content": ""}
        return {"warning_letters": [], "extracted_content": ""}
    finally: 
        # Clean up Browser-Use session
        try:
            await session.kill()
        except Exception:
            pass
        # Close Playwright browser if connected
        try:
            if 'playwright_browser' in locals() and playwright_browser:
                await playwright_browser.close()
        except Exception:
            pass
        # Terminate external Chrome if we started it
        try:
            if chrome_process and getattr(chrome_process, 'returncode', None) is None:
                chrome_process.terminate()
        except Exception:
            pass


def _pick_task_template(website: str) -> str:
    """Return the appropriate rental task template.

    Falls die übergebene URL fehlt oder nur ein Markenname ("sixt", "europcar", ...)
    eingegeben wurde, versuchen wir anhand des Roh-Strings den richtigen Template-Typ
    zu erkennen, bevor wir auf das generische Template zurückfallen.
    """
    raw = (website or "").strip()
    host = urlparse(raw).netloc.lower()
    # Wenn keine echte Domain erkannt wurde (host leer), nutzen wir den gesamten String als Basis
    basis = host or raw.lower()

    # 1. Host-basierte Erkennung (bevorzugt, wenn echte Domain vorhanden ist)
    if "sixt" in host:
        return _SIXT_TASK_TEMPLATE
    if "wucherpfennig" in host:
        return _WUCHER_TASK_TEMPLATE
    if "europcar" in host:
        return _EUROPCAR_TASK_TEMPLATE

    # 2. Brand-Fallback, wenn nur ein Keyword ohne vollqualifizierte Domain geliefert wurde
    if "sixt" in basis:
        return _SIXT_TASK_TEMPLATE
    if "wucher" in basis or "pfennig" in basis:
        return _WUCHER_TASK_TEMPLATE
    if "europcar" in basis:
        return _EUROPCAR_TASK_TEMPLATE

    # 3. Fallback
    return _GENERIC_RENTAL_TASK
    
# Render rental search task string from template
def _build_task_for_url(website: str, pickup: str, start: str, end: str, vehicle: Optional[str]) -> str:
    tmpl = _pick_task_template(website)
    # Escape all braces first, then restore placeholders we actually want to substitute.
    safe = tmpl.replace('{', '{{').replace('}', '}}')
    for key in ("website", "pickup", "start", "end", "vehicle"):
        safe = safe.replace('{{' + key + '}}', '{' + key + '}')
    rendered = safe.format(website=website, pickup=pickup, start=start, end=end, vehicle=vehicle or "")
    return rendered

# ----------------- Custom Cars tool integration -----------------
class Cars(BaseModel):
    name: str = Field(description='The name of the car, e.g. "Toyota Camry"')
    price: float = Field(description='The price of the car as float in €, e.g. 25000.0')
    engine_type: Optional[str] = Field(default=None, description='The engine type, e.g. "electric", "hybrid", "gas"')
    transmission: Optional[str] = Field(default=None, description='The transmission type, e.g. "automatic", "manual"')
    rental_company: Optional[str] = Field(default=None, description='The rental company, e.g. "Sixt"')

    # (no change; global save_cars tool now registered dynamically in _register_common_tools)
   
# Render FDA task from template
def _build_task_for_url_fda(
    website: str,
    issuing_office: Optional[str] = "",
    letter_issue_date: Optional[str] = "",
    posted_date: Optional[str] = "",
    letter_type: Optional[str] = "",
    year: Optional[str] = "",
) -> str:
    tmpl = FDA_CASE_TASK
    return tmpl.format(website=website, issuing_office=issuing_office, letter_issue_date=letter_issue_date, posted_date=posted_date, letter_type=letter_type, year=year)

# Search rental cars with browser_use
@tool
def search_mietwagen(query: MietwagenQuery) -> dict:
    """
    Search rental cars on the given URL using browser_use.
    Returns: {"offers":[{car_name, category, price, detail_url, pickup, start, end}], "extracted_content": "..."}
    """
    website = str(query.url or "").strip()
    # Early website normalization to force right domain if missing
    try:
        w_lower = website.lower()

        # Known brand-specific normalizations
        if "europcar" in w_lower and "/de-de" not in w_lower:
            website = "https://www.europcar.de/de-de"
            logger.info("Normalized Europcar URL to German locale: %s", website)
        # if "sixt" in w_lower and "de" not in w_lower:
        #     website = "https://www.sixt.de/"
        #     logger.info("Normalized Sixt URL to German locale: %s", website)
        if "wucherpfennig" in w_lower and "de" not in w_lower:
            website = "https://www.wucherpfennig.de/"
            logger.info("Normalized Wucherpfennig URL to German locale: %s", website)

        # # General normalization: if user provided only a brand/keyword (e.g., "hertz"),
        # # build a German domain like https://www.<brand>.de
        # if website and not re.match(r'^[a-z]+://', website) and '.' not in w_lower:
        #     brand = re.sub(r'[^a-z0-9\-]+', '', w_lower)
        #     if brand:
        #         website = f"https://www.{brand}.de"
        #         logger.info("Normalized keyword to German domain: %s -> %s", w_lower, website)

        # # If still missing scheme but contains a domain (e.g., "hertz.de"), prefix https://
        # if website and not re.match(r'^https?://', website):
        #     website = "https://" + website.lstrip("/")
        #     logger.info("Prefixed scheme to URL: %s", website)
    except Exception:
        pass
    task = _build_task_for_url(
        website=website,
        pickup=query.pickup,
        start=query.start,
        end=query.end,
        vehicle=query.vehicle,
    )

    data = _run_coro_blocking(_run_browser_task, task, 'mietwagen', website=website)  # may be Offers model OR dict OR JSON str
    try:
        logger.info("search_mietwagen raw data type=%s keys=%s", type(data).__name__, list(data.keys()) if isinstance(data, dict) else None)
    except Exception:
        pass

    # --- normalize top-level payload to dict ---
    if isinstance(data, Offers):
        payload: Dict[str, Any] = data.model_dump()
    elif isinstance(data, BaseModel):  # any other pydantic model
        payload = data.model_dump()
    elif isinstance(data, dict):
        payload = data
    elif isinstance(data, (str, bytes, bytearray)):
        payload = json.loads(data)
    else:
        payload = {"offers": [], "extracted_content": ""}

    raw_offers = payload.get("offers", []) or []
    out: List[Dict[str, Any]] = []

    # allow more than 25 (was limiting full extraction); adjust as needed
    for o in raw_offers[:60]:
        # each item may be an Offer model or a dict
        if isinstance(o, BaseModel):
            o = o.model_dump()
        if not isinstance(o, dict):
            continue

        name = o.get("car_name") or ""
        category = o.get("category") or ""
        price = _as_float_price(o.get("price"))
        if price is None:
            continue

        url = o.get("detail_url")
        if url is not None:
            url = str(url)  # HttpUrl -> str
            if url.startswith("/"):
                url = urljoin(website, url)

        out.append({
            "car_name": name,
            "category": category,
            "price": price,
            "detail_url": url,
            "pickup": query.pickup,
            "start": query.start,
            "end": query.end,
        })

    # Decide on extracted_content and apply Sixt-specific guardrails
    src_url = str(payload.get("extracted_content") or "").strip()
    host = urlparse(website).netloc.lower()

    if "sixt.de" in host:
        # For Sixt, only accept results pages, not the homepage/root.
        # Valid results often contain "offerlist", "betafunnel", or "zen_" params.
        def _is_sixt_results(u: str) -> bool:
            u = (u or "").lower()
            return (
                "offerlist" in u or
                "betafunnel" in u or
                "zen_" in u
            )

        # Reject if missing/blank or clearly homepage
        homepage_variants = {
            "https://www.sixt.de/", "http://www.sixt.de/",
            "https://sixt.de/", "http://sixt.de/",
            "https://www.sixt.de", "http://www.sixt.de",
            "https://sixt.de", "http://sixt.de",
        }

        if (not src_url) or (src_url in homepage_variants) or (not _is_sixt_results(src_url)):
            # Discard extracted offers to avoid false positives from homepage tiles
            out = []
            src_url = ""

    # For non-Sixt or valid Sixt, default to website if src_url still empty.
    # Do NOT override empty when we explicitly blanked it due to Sixt homepage/invalid results.
    if not src_url and "sixt.de" not in host:
        src_url = website

    # Preserve screenshot key if provided by underlying browser task (incl. fallback)
    car_key = payload.get("car_screenshot_key")
    try:
        logger.info("search_mietwagen payload car_screenshot_key BEFORE result assembly=%s", car_key)
    except Exception:
        pass

    result = {
        "offers": out,
        "extracted_content": src_url,
        "car_screenshot_key": car_key,
        "agent_gif_key": payload.get("agent_gif_key"),
    }

    try:
        logger.info("search_mietwagen result car_screenshot_key=%s offers=%d", result.get('car_screenshot_key'), len(result.get('offers') or []))
    except Exception:
        pass

    # high-level summary
    logger.info(
        "mietwagen parsed: offers=%d src=%s pickup=%s start=%s end=%s",
        len(result["offers"]),
        result["extracted_content"],
        getattr(query, "pickup", None),
        getattr(query, "start", None),
        getattr(query, "end", None),
    )
    return result    

    
# ---- FDA ----


from typing import Any, Dict, List
from urllib.parse import urljoin
import json

# Fetch FDA warning letters with browser_use
@tool
def fetch_fda_letters(query: FdaQuery) -> dict:
    """Fetch FDA warning letters. Returns {'warning_letters': [...], 'extracted_content': str, 'rows': [...], 'count': N}."""
    website = str(query.url or FDA_BASE_URL)

    task = _build_task_for_url_fda(
        website=website,
        issuing_office=query.issuing_office or "",
        letter_issue_date=query.letter_issue_date,   
        posted_date=query.posted_date,
        letter_type=query.letter_type,
        year=query.year or "",
    )

    raw = _run_coro_blocking(_run_browser_task, task, "warning_letters")

    # Normalize payload
    if isinstance(raw, BaseModel):
        payload: Dict[str, Any] = raw.model_dump()
    elif isinstance(raw, dict):
        payload = raw
    elif isinstance(raw, (str, bytes, bytearray)):
        try:
            s = raw.decode("utf-8", "ignore") if not isinstance(raw, str) else raw
            payload = json.loads(s)
        except Exception:
            payload = {"warning_letters": [], "extracted_content": ""}
    else:
        payload = {"warning_letters": [], "extracted_content": ""}

    items = payload.get("warning_letters") or payload.get("rows") or []
    out: List[Dict[str, Any]] = []

    for it in items:
        if isinstance(it, BaseModel):
            it = it.model_dump()
        if not isinstance(it, dict):
            continue

        posted  = it.get("posted_date") or ""
        issued  = it.get("letter_issue_date") or ""
        company = it.get("company_name") or ""
        office  = it.get("issuing_office") or ""
        subject = it.get("subject") or it.get("title") or ""
        link    = it.get("link") or it.get("url") or ""

        if isinstance(link, str) and link.startswith("/"):
            link = urljoin(website, link)

        out.append({
            "posted_date": posted,
            "letter_issue_date": issued,
            "company_name": company,
            "issuing_office": office,
            "subject": subject,
            "link": link,
        })

    result = {
        "warning_letters": out,
        "extracted_content": payload.get("extracted_content") or website,
        "rows": out,
        "count": len(out),
    }    

    logger.info(
        "FDA letters parsed: count=%d office=%s year=%s type=%s posted_bucket=%s issue_bucket=%s src=%s",
        len(result.get("warning_letters") or []),
        getattr(query, "issuing_office", "") or "",
        getattr(query, "year", "") or "",
        getattr(query, "letter_type", "") or "",
        getattr(query, "posted_date", "") or "",
        getattr(query, "letter_issue_date", "") or "",
        result.get("extracted_content", "") or "",
    )
    return result

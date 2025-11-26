/* eslint-disable @typescript-eslint/no-explicit-any */
/* eslint-disable no-unsafe-finally */
// src/pages/ChatPage.tsx
import React, { useRef, useEffect, useMemo, useState } from "react";
import { Link, useLocation, useNavigate, useParams } from "react-router-dom";
import ChatInput from "@/components/chat/ChatInput";
import {
  useChatById,
  loadMessagesFromServer,
  useChatMessage,
} from "@/hooks/chat/useChatHook";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowDown,
  ZoomIn,
  ZoomOut,
  ExternalLink,
  Loader2,
  CheckCircle2,
  Calendar,
  Clock,
  Tag,
  Building2,
  Link2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import WelcomeChatScreen from "@/components/chat/WelcomeChatScreen";
import { FaRobot } from "react-icons/fa";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { useArchiveEntry } from "@/hooks/tools/useArchiveEntry";
import { toast } from "sonner";
import { useChatStore } from "@/store/useChatStore";

/* ---------------- Types ---------------- */

type OffersPayload = {
  type: "offers";
  total: number;
  shown: number;
  source?: string | null;
  offers: Array<{
    carName: string;
    category: string;
    price: string; // formatted or raw string, display as-is
    pickup: string;
    start: string;
    end: string;
    url?: string | null;
  }>;
};

type ScrapeAckPayload = {
  type: "scrape_ack";
  jobId: number | string;
  name: string;
  url: string;
  interval: string; // e.g. "15m", "6h", "1d", "1w" or localized string
  label?: string | null;
  createdAt?: string | number | null; // ISO or epoch ms
};

type FdaLettersPayload = {
  type: "fda_letters";
  total: number;
  source?: string | null;
  letters: Array<{
    companyName: string;
    subject: string;
    letterIssueDate: string;
    postedDate: string;
    issuingOffice: string;
    link?: string | null;
  }>;
};

type ChatMessage = {
  sender: "user" | "assistant";
  text: string;
  timestamp?: number;
  pending?: boolean;

  // Media fields (car search)
  carScreenshotKey?: string;
  car_screenshot_key?: string;
  screenshot_data_url?: string;
  agent_gif_key?: string;

  // Structured payloads
  payload?: OffersPayload | ScrapeAckPayload | FdaLettersPayload | Record<string, unknown>;
};

type ChatLike = { id: string; name: string; messages: ChatMessage[] };

/* ---------------- Runtime env ---------------- */

const API_BASE = import.meta.env.VITE_API_URL ?? "";

/* ---------------- Helpers ---------------- */

function mediaUrlForKey(key: string) {
  return `${API_BASE}/media/by-key?key=${encodeURIComponent(key)}`;
}
function formatTime(ts?: number) {
  if (!ts) return "";
  const d = new Date(ts);
  return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
function formatDateTimeish(value?: string | number | null) {
  if (!value) return "";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString([], { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
}
function extractJobId(text: string): string | null {
  const mJob = text.match(/(?:^|\b)Job\s*(?:#|Nr\.?|–|-)?\s*(\d+)\b/i);
  return mJob ? mJob[1] : null;
}
function extractScreenshotUrl(text: string): string | null {
  const mS = text.match(/screenshot[^:\n]*:\s*(https?:\/\/\S+)/i);
  if (mS) return mS[1];
  const mImg = text.match(/https?:\/\/[^\s)]+?\.(?:png|jpe?g|webp|gif)(\?[^\s)]*)?/i);
  if (mImg) return mImg[0];
  const mBucket = text.match(/https?:\/\/[^\s)]+webscraper-screenshots[^\s)]*/i);
  if (mBucket) return mBucket[0];
  return null;
}
function normalizeScreenshotUrl(u?: string) {
  if (!u) return "";
  if (/^(https?:|data:)/i.test(u)) return u;
  if (u.startsWith("//")) return window.location.protocol + u;
  if (/^[a-z0-9.-]+:\d+\//i.test(u)) return `http://${u}`;
  return `${API_BASE}${u.startsWith("/") ? u : `/${u}`}`;
}
function isMixedContent(url: string) {
  return typeof window !== "undefined" && window.location.protocol === "https:" && /^http:\/\//i.test(url);
}
async function reasonForImageFailure(url: string): Promise<string> {
  if (typeof navigator !== "undefined" && !navigator.onLine) return "Keine Internetverbindung.";
  if (isMixedContent(url)) return "Vom Browser blockiert (Mixed Content: HTTPS-Seite lädt HTTP-Bild).";
  if (!/^https?:\/\//i.test(url)) return "Ungültige oder unvollständige Bild-URL.";
  try {
    const ac = new AbortController();
    const t = setTimeout(() => ac.abort(), 4000);
    const res = await fetch(url, { method: "HEAD", signal: ac.signal });
    clearTimeout(t);
    if (!res.ok) {
      if (res.status === 405) return "Server erlaubt HEAD nicht; Bild könnte per GET ladbar sein.";
      if (res.status === 404) return "Nicht gefunden (404).";
      if (res.status === 403) return "Zugriff verweigert (403).";
      if (res.status === 401) return "Nicht angemeldet/autorisiert (401).";
      if (res.status >= 500) return "Serverfehler (5xx).";
      return `Fehlerstatus ${res.status}.`;
    }
    return "Durch Hotlink-Schutz oder CORS-Regeln blockiert.";
  } catch (err: any) {
    if (err?.name === "AbortError") return "Zeitüberschreitung beim Laden.";
    return "Netzwerkfehler oder durch CORS blockiert.";
  }
}
async function openImageInNewTabSafe(src: string) {
  if (!src) return;
  if (/^(https?:|blob:)/i.test(src)) {
    window.open(src, "_blank", "noopener,noreferrer");
    return;
  }
  const resp = await fetch(src);
  const blob = await resp.blob();
  const blobUrl = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = blobUrl;
  a.target = "_blank";
  a.rel = "noopener noreferrer";
  a.click();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 10_000);
}

/* ---------------- Rich text helpers (for non-payload messages) ---------------- */

function renderAssistantText(text: string) {
  const id = extractJobId(text);
  if (id) {
    const url = `/tools/overview?open=${id}`;
    return (
      <>
        {text}{" "}
        <Link to={url} className="text-teal-600 underline">
          Zum Job springen
        </Link>
      </>
    );
  }
  if (/^\s*READY:/i.test(text) || /please confirm/i.test(text)) {
    return (
      <>
        {text}{" "}
        <Link to="/tools/overview" className="text-teal-600 underline">
          Scraping-Overview öffnen
        </Link>
      </>
    );
  }

  // Markdown-style [Quelle](https://...)
  const md = text.match(/\[Quelle\]\((https?:\/\/[^)\s]+)\)/i);
  if (md) {
    const url = md[1];
    const before = text.slice(0, md.index || 0);
    const after = text.slice((md.index || 0) + md[0].length);
    return (
      <>
        {before}
        <a href={url} target="_blank" rel="noopener noreferrer" className="text-teal-600 underline break-all" title={url}>
          Quelle
        </a>
        {after}
      </>
    );
  }

  // "Quelle: <multiline url>"
  const lines = text.split(/\n/);
  const out: React.ReactNode[] = [];
  let i = 0;
  const urlChar = /^[A-Za-z0-9._~:\/#[\]@!$&'()*+,;=%?-]+$/;
  while (i < lines.length) {
    const line = lines[i];
    const m = line.match(/^(.*?)(Quelle:)\s*(https?:\/\/.*)?$/i);
    if (!m) {
      out.push(line);
      if (i < lines.length - 1) out.push("\n");
      i++;
      continue;
    }
    const before = m[1] || "";
    const urlStart = (m[3] || "").trim();
    let glued = urlStart;
    let j = i + 1;
    while (j < lines.length) {
      const cont = lines[j].trim();
      if (!cont) break;
      if (!urlChar.test(cont)) break;
      glued += cont;
      j++;
    }
    const sanitized = glued.replace(/\s+/g, "").replace(/[),.;]+$/, "");
    out.push(before);
    if (sanitized.startsWith("http")) {
      out.push(
        <a
          key={`quelle-${i}`}
          href={sanitized}
          target="_blank"
          rel="noopener noreferrer"
          className="text-teal-600 underline break-all"
          title={sanitized}
        >
          Quelle
        </a>
      );
    } else {
      out.push(line);
    }
    if (j < lines.length) out.push("\n");
    i = Math.max(j, i + 1);
  }
  return <>{out}</>;
}

/* ---------------- Offers text parser (fallback only) ---------------- */

type ParsedOffer = {
  carName: string;
  category: string;
  price: string;
  pickup: string;
  start: string;
  end: string;
  url?: string;
};
type ParsedOffersBlock = {
  total: number;
  shown: number;
  offers: ParsedOffer[];
  source?: string;
};

function parseOffersMessage(text: string): ParsedOffersBlock | null {
  const firstLine = text.split("\n")[0]?.trim() || "";
  const head = firstLine.match(/Angebote\s*\(\s*(\d+)\s*gesamt,\s*zeige\s*(\d+)\s*\)\s*:/i);
  if (!head) return null;

  const total = Number(head[1] || "0");
  const shown = Number(head[2] || "0");

  const lines = text.split("\n").slice(1);
  const offers: ParsedOffer[] = [];

  for (const raw of lines) {
    const l = raw.trim();
    if (!l) continue;
    if (/^Quelle:/i.test(l)) continue;

    const m =
      l.match(
        /^-\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*→\s*(.*?)(?:\s*<([^>]+)>)?\s*$/
      ) || undefined;

    if (!m) continue;
    const [, carName, category, price, pickup, start, end, url] = m;
    offers.push({
      carName: (carName || "—").trim(),
      category: (category || "—").trim(),
      price: (price || "—").trim(),
      pickup: (pickup || "—").trim(),
      start: (start || "—").trim(),
      end: (end || "—").trim(),
      url: url?.trim(),
    });
  }

  let source: string | undefined;
  const srcMatch = text.match(/^\s*Quelle:\s*(https?:\/\/\S.*?)\s*$/im);
  if (srcMatch) {
    source = srcMatch[1].replace(/[),.;]+$/, "");
  }

  return { total, shown, offers, source };
}

/* ---------------- Cards Components ---------------- */

/** Cards-only, compact offers (same visual system used across all payloads) */
function CarOffersMessage({
  rawText,
  payload,
  onOpenImage,
  screenshotPreviewUrl,
  gifUrl,
}: {
  rawText: string;
  payload?: OffersPayload;
  onOpenImage: (url: string) => void;
  screenshotPreviewUrl?: string;
  gifUrl?: string;
}) {
  const fromPayload = !!payload && payload.type === "offers";
  const parsed = useMemo(() => {
    if (fromPayload) return null;
    return parseOffersMessage(rawText);
  }, [rawText, fromPayload]);

  const total = fromPayload ? (payload as OffersPayload).total : parsed?.total ?? 0;
  const shown = fromPayload ? (payload as OffersPayload).shown : parsed?.shown ?? 0;
  const source = fromPayload ? (payload as OffersPayload).source ?? undefined : parsed?.source;
  const offers = fromPayload ? (payload as OffersPayload).offers : parsed?.offers ?? [];

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <div className="text-[12px] uppercase tracking-wide text-teal-600 font-semibold">
            Mietwagen-Angebote
          </div>
          <div className="text-lg font-bold text-gray-800">
            {shown} von {total} Treffer{total !== 1 ? "n" : ""}
          </div>
        </div>
        {source ? (
          <a
            href={source}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-xs text-teal-700 hover:underline"
            title="Quelle öffnen"
          >
            <ExternalLink size={14} />
            Quelle
          </a>
        ) : null}
      </div>

      {/* Media row (optional) */}
      {(screenshotPreviewUrl || gifUrl) && (
        <div className="flex flex-row items-start gap-4 flex-wrap">
          {screenshotPreviewUrl ? (
            <div className="flex flex-col">
              <div className="text-[10px] leading-none text-gray-500 mb-1">Screenshot</div>
              <button
                type="button"
                onClick={() => onOpenImage(screenshotPreviewUrl)}
                className="block rounded-xl border border-gray-200 overflow-hidden bg-white hover:shadow-md focus:outline-none"
                title="Screenshot öffnen"
              >
                <img
                  src={screenshotPreviewUrl}
                  alt="Screenshot-Vorschau"
                  className="max-h-40 w-auto object-cover"
                  onError={async (e: React.SyntheticEvent<HTMLImageElement>) => {
                    (e.currentTarget as HTMLImageElement).style.display = "none";
                    const reason = await reasonForImageFailure(screenshotPreviewUrl);
                    toast.error(`Bild konnte nicht geladen werden: ${reason}`);
                  }}
                />
              </button>
            </div>
          ) : null}

          {gifUrl ? (
            <div className="flex flex-col">
              <div className="text-[10px] leading-none text-gray-500 mb-1">Agent-GIF</div>
              <button
                type="button"
                onClick={() => {
                  const restartUrl = `${gifUrl}${gifUrl.includes("?") ? "&" : "?"}restart=${Date.now()}`;
                  onOpenImage(restartUrl);
                }}
                className="block rounded-xl border border-gray-200 overflow-hidden bg-white hover:shadow-md focus:outline-none"
                title="Agent-GIF öffnen"
              >
                <img
                  src={gifUrl}
                  alt="Agent GIF"
                  className="max-h-40 w-auto object-cover"
                  onError={() => {
                    toast.error("GIF konnte nicht geladen werden.");
                  }}
                />
              </button>
            </div>
          ) : null}
        </div>
      )}

      {/* Cards grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {offers.map((o, i) => (
          <div key={i} className="rounded-2xl border border-teal-100 bg-white shadow-sm hover:shadow-md transition-shadow p-3">
          <div className="flex items-start justify-between gap-3">
              <div className="min-w-0">
                <div className="text-sm font-semibold text-gray-900 truncate">{o.carName}</div>
                <div className="text-[12px] text-gray-500">{o.category}</div>
              </div>
              <div className="text-right">
                <div className="text-base font-extrabold text-teal-700">{o.price}</div>
                <div className="text-[10px] text-gray-400">Preis pro Tag</div>
              </div>
            </div>

            <div className="mt-2 grid grid-cols-2 gap-2 text-[13px]">
              <div className="rounded-lg bg-teal-50/60 px-2.5 py-2 border border-teal-100">
                <div className="text-[10px] uppercase tracking-wide text-teal-700">Abholung</div>
                <div className="font-medium text-gray-800">{o.pickup}</div>
                <div className="text-gray-500">{o.start}</div>
              </div>
              <div className="rounded-lg bg-cyan-50/60 px-2.5 py-2 border border-cyan-100">
                <div className="text-[10px] uppercase tracking-wide text-cyan-700">Rückgabe</div>
                <div className="font-medium text-gray-800">{o.pickup}</div>
                <div className="text-gray-500">{o.end}</div>
              </div>
            </div>

            <div className="mt-2 flex items-center justify-between">
              {o.url ? (
                <a href={o.url} target="_blank" rel="noopener noreferrer" className="text-[13px] text-teal-700 underline inline-flex items-center gap-1" title="Zur Buchung">
                  <ExternalLink size={14} />
                  Zur Buchung
                </a>
              ) : (
                <span className="text-[13px] text-gray-400"></span>
              )}

              {o.url ? (
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(o.url!);
                      toast.success("Link kopiert");
                    } catch {
                      toast.error("Kopieren fehlgeschlagen");
                    }
                  }}
                  className="text-[12px] border rounded px-2 py-1"
                  title="Link kopieren"
                >
                  Link kopieren
                </button>
              ) : null}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/** More “professional” job card with icon, badges, & CTAs */
function ScrapeAckMessage({ payload }: { payload: ScrapeAckPayload }) {
  const overviewLink = "/tools/overview";
  const jobLink = `/tools/overview?open=${encodeURIComponent(String(payload.jobId))}`;

  return (
    <div className="rounded-2xl border border-emerald-100 bg-white shadow-sm p-4">
      <div className="flex items-start gap-3">
        <div className="shrink-0 mt-0.5">
          <div className="h-9 w-9 rounded-full bg-emerald-50 border border-emerald-100 flex items-center justify-center">
            <CheckCircle2 className="text-emerald-600" size={18} />
          </div>
        </div>

        <div className="min-w-0 flex-1">
          <div className="flex items-center justify-between gap-3">
            <div className="min-w-0">
              <div className="text-[12px] uppercase tracking-wide text-emerald-700 font-semibold">
                Job erstellt
              </div>
              <div className="text-lg font-bold text-gray-900 truncate">{payload.name || "ohne Titel"}</div>
            </div>
            <div className="text-right text-[11px] text-gray-500">
              {payload.createdAt ? <>erstellt&nbsp;{formatDateTimeish(payload.createdAt)}</> : null}
            </div>
          </div>

          <div className="mt-2 text-sm text-gray-700 break-all">
            <a href={payload.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-emerald-700 underline" title={payload.url}>
              <Link2 size={14} />
              {payload.url}
            </a>
          </div>

          <div className="mt-3 flex flex-wrap gap-2">
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-1 text-[12px] text-emerald-800">
              <Clock size={14} />
              Intervall: {payload.interval}
            </span>
            {payload.label ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-cyan-200 bg-cyan-50 px-2 py-1 text-[12px] text-cyan-800">
                <Tag size={14} />
                Label: {payload.label}
              </span>
            ) : null}
            <span className="inline-flex items-center gap-1 rounded-full border border-gray-200 bg-gray-50 px-2 py-1 text-[12px] text-gray-700">
              # {String(payload.jobId)}
            </span>
          </div>

          <div className="mt-3 flex items-center gap-3">
            <a href={overviewLink} className="text-sm text-emerald-700 underline inline-flex items-center gap-1">
              <ExternalLink size={16} />
              Overview öffnen
            </a>
            <a href={jobLink} className="text-sm text-emerald-700 underline inline-flex items-center gap-1">
              <ExternalLink size={16} />
              Zum Job
            </a>
          </div>

          <p className="mt-2 text-[13px] text-gray-600">
            In der Overview findest du Screenshots, letzte Läufe, Fehler und Logs.
          </p>
        </div>
      </div>
    </div>
  );
}

/** FDA warning letters rendered as compact cards (visually aligned with cars) */
function FdaLettersMessage({ payload }: { payload: FdaLettersPayload }) {
  const { total, source, letters } = payload;

  return (
    <div className="space-y-4">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <div className="text-[12px] uppercase tracking-wide text-indigo-600 font-semibold">FDA Warning Letters</div>
          <div className="text-lg font-bold text-gray-800">
            {total} Ergebnis{total !== 1 ? "se" : ""}
          </div>
        </div>
        {source ? (
          <a href={source} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-xs text-indigo-700 hover:underline" title="Source öffnen">
            <ExternalLink size={14} />
            Source
          </a>
        ) : null}
      </div>

      {/* Cards grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
        {letters.map((l, i) => (
          <div key={i} className="rounded-2xl border border-indigo-100 bg-white shadow-sm hover:shadow-md transition-shadow p-3">
            <div className="min-w-0">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <div className="text-sm font-semibold text-gray-900 truncate">{l.companyName || "—"}</div>
                  <div className="mt-0.5 text-[12px] text-gray-600">{l.subject || "(no subject)"}</div>
                </div>
                <div className="shrink-0 hidden sm:block">
                  <div className="h-8 w-8 rounded-full bg-indigo-50 border border-indigo-100 flex items-center justify-center">
                    <Building2 className="text-indigo-600" size={16} />
                  </div>
                </div>
              </div>

              <div className="mt-2 grid grid-cols-2 gap-2 text-[12px]">
                <div className="rounded-lg bg-indigo-50/60 px-2.5 py-2 border border-indigo-100">
                  <div className="text-[10px] uppercase tracking-wide text-indigo-700 inline-flex items-center gap-1">
                    <Calendar size={12} />
                    Issued
                  </div>
                  <div className="text-gray-800">{l.letterIssueDate || "—"}</div>
                </div>
                <div className="rounded-lg bg-violet-50/60 px-2.5 py-2 border border-violet-100">
                  <div className="text-[10px] uppercase tracking-wide text-violet-700">Posted</div>
                  <div className="text-gray-800">{l.postedDate || "—"}</div>
                </div>
              </div>

              <div className="mt-2 flex items-center justify-between">
                <span className="text-[12px] text-gray-500">Office: {l.issuingOffice || "—"}</span>
                {l.link ? (
                  <a
                    href={l.link}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-[13px] text-indigo-700 underline inline-flex items-center gap-1"
                    title="Letter öffnen"
                  >
                    <ExternalLink size={14} />
                    öffnen
                  </a>
                ) : (
                  <span className="text-[12px] text-gray-400">Kein Link</span>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* -------------- Assistant bubble -------------- */

function AssistantMessage({
  text,
  onOpenImage,
  carScreenshotKey,
  dataUrl,
  agentGifKey,
  payload,
}: {
  text: string;
  onOpenImage: (url: string) => void;
  carScreenshotKey?: string;
  dataUrl?: string;
  agentGifKey?: string;
  payload?: OffersPayload | ScrapeAckPayload | FdaLettersPayload | Record<string, unknown>;
}) {
  // Car-offer media handling
  function extractScreenshotKey(t: string): string | null {
    const m = t.match(/Screenshot-Key:\s*([0-9]{8}-[0-9]{6}-[a-f0-9]{32}\.(?:png|jpg|jpeg|webp))/i);
    return m ? m[1] : null;
  }
  function extractGifKey(t: string): string | null {
    const m = t.match(/GIF-Key:\s*([0-9]{8}-[0-9]{6}-[a-f0-9]{32}\.gif)/i);
    return m ? m[1] : null;
  }

  const directUrl = extractScreenshotUrl(text);
  const jobIdStr = extractJobId(text);
  const jobIdNum = jobIdStr ? Number(jobIdStr) : null;
  const archive = useArchiveEntry(jobIdNum);

  const fetchedUrl = normalizeScreenshotUrl(archive.data?.screenshot);
  const key = carScreenshotKey || extractScreenshotKey(text);
  const carUrl = key ? mediaUrlForKey(key) : "";
  const gifKey = agentGifKey || extractGifKey(text);
  const gifUrl = gifKey ? mediaUrlForKey(gifKey) : "";

  const screenshotCandidates = [dataUrl, carUrl, directUrl, fetchedUrl].filter(Boolean) as string[];
  const [screenshotPreviewUrl, setScreenshotPreviewUrl] = useState<string>(screenshotCandidates[0] ?? "");
  useEffect(() => {
    setScreenshotPreviewUrl(screenshotCandidates[0] ?? "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dataUrl, carUrl, directUrl, fetchedUrl]);

  // Prefer JSON payloads
  const offersPayload = payload && (payload as OffersPayload).type === "offers" ? (payload as OffersPayload) : undefined;
  const scrapeAckPayload =
    payload && (payload as ScrapeAckPayload).type === "scrape_ack" ? (payload as ScrapeAckPayload) : undefined;
  const fdaPayload =
    payload && (payload as FdaLettersPayload).type === "fda_letters" ? (payload as FdaLettersPayload) : undefined;

  if (scrapeAckPayload) {
    return <ScrapeAckMessage payload={scrapeAckPayload} />;
  }

  if (fdaPayload) {
    return <FdaLettersMessage payload={fdaPayload} />;
  }

  if (offersPayload) {
    return (
      <CarOffersMessage
        rawText={text}
        payload={offersPayload}
        onOpenImage={onOpenImage}
        screenshotPreviewUrl={screenshotPreviewUrl || undefined}
        gifUrl={gifUrl || undefined}
      />
    );
  }

  // Fallback: old plain-text offers block
  const looksLikeOffers = /^Angebote\s*\(\d+\s*gesamt,\s*zeige\s*\d+\)\s*:/i.test(text);
  if (looksLikeOffers) {
    return (
      <CarOffersMessage
        rawText={text}
        onOpenImage={onOpenImage}
        screenshotPreviewUrl={screenshotPreviewUrl || undefined}
        gifUrl={gifUrl || undefined}
      />
    );
  }

  // Default: plain text (+ optional media)
  return (
    <>
      <p className="whitespace-pre-wrap break-words leading-relaxed">{renderAssistantText(text)}</p>

      {screenshotPreviewUrl || gifUrl ? (
        <div className="mt-2 flex flex-row items-start gap-10 flex-wrap">
          {screenshotPreviewUrl ? (
            <div className="flex flex-col items-start">
              <div className="text-[11px] leading-none text-gray-500 mb-0.5">Screenshot</div>
              <button
                type="button"
                onClick={() => onOpenImage(screenshotPreviewUrl)}
                className="block rounded-lg border border-gray-200 overflow-hidden hover:shadow-md focus:outline-none"
                title="Screenshot öffnen"
              >
                <img
                  src={screenshotPreviewUrl}
                  alt="Screenshot-Vorschau"
                  className="max-h-40 w-auto object-cover"
                  onError={async (e: React.SyntheticEvent<HTMLImageElement>) => {
                    const img = e.currentTarget as HTMLImageElement;
                    if (carUrl && screenshotPreviewUrl !== carUrl) {
                      setScreenshotPreviewUrl(carUrl);
                      return;
                    }
                    img.style.display = "none";
                    const reason = await reasonForImageFailure(screenshotPreviewUrl);
                    toast.error(`Bild konnte nicht geladen werden: ${reason}`);
                  }}
                />
              </button>
            </div>
          ) : null}

          {gifUrl ? (
            <div className="flex flex-col items-start">
              <div className="text-[11px] leading-none text-gray-500 mb-0.5">Agent-GIF</div>
              <button
                type="button"
                onClick={() => {
                  const restartUrl = `${gifUrl}${gifUrl.includes("?") ? "&" : "?"}restart=${Date.now()}`;
                  onOpenImage(restartUrl);
                }}
                className="block rounded-lg border border-gray-200 overflow-hidden hover:shadow-md focus:outline-none"
                title="Agent-GIF öffnen"
              >
                <img
                  src={gifUrl}
                  alt="Agent-GIF"
                  className="max-h-40 w-auto object-cover"
                  onError={() => {
                    toast.error("GIF konnte nicht geladen werden.");
                  }}
                />
              </button>
            </div>
          ) : null}
        </div>
      ) : jobIdNum ? (
        archive.isLoading ? <div className="mt-3 h-24 w-40 bg-gray-100 animate-pulse rounded-md border border-gray-200" /> : null
      ) : null}
    </>
  );
}

/* -------------- Page -------------- */

export default function ChatPage() {
  // 🔑 Wait for Zustand persistence to rehydrate before fetching/merging
  const hasHydrated = useChatStore((s: { hasHydrated: boolean }) => s.hasHydrated);

  const bottomRef = useRef<HTMLDivElement>(null);
  const { chatId } = useParams<{ chatId: string }>();
  const location = useLocation();
  const navigate = useNavigate();

  const chat = useChatById(chatId);
  const safeChatId = (chat?.id ?? chatId ?? "") as string;

  const { sendMessage } = useChatMessage({
    chatId: safeChatId,
    chatTitle: chat?.name,
  });

  // Persist only the input text (optional)
  const [inputValue, setInputValue] = useState("");
  useEffect(() => {
    if (!safeChatId) return;
    const saved = localStorage.getItem(`input:${safeChatId}`);
    if (saved !== null) setInputValue(saved);
  }, [safeChatId]);
  useEffect(() => {
    if (!safeChatId) return;
    localStorage.setItem(`input:${safeChatId}`, inputValue);
  }, [safeChatId, inputValue]);

  const [lightboxUrl, setLightboxUrl] = useState<string | null>(null);
  const [zoomed, setZoomed] = useState(false);
  const sentOnceRef = useRef(false);

  // Messages from (persisted) store; accept snake_case from backend
  const messages: ChatMessage[] = useMemo(() => {
    const raw = (chat as unknown as ChatLike | undefined)?.messages ?? [];
    return raw.map((m) => ({
      ...m,
      carScreenshotKey: (m as any)?.carScreenshotKey ?? (m as any)?.car_screenshot_key,
    }));
  }, [chat]);

  // ⛔️ Do not sync with server until store is rehydrated
  useEffect(() => {
    if (!hasHydrated) return;
    if (!chatId) return;
    let cancelled = false;
    (async () => {
      try {
        await loadMessagesFromServer(chatId); // MERGE: keeps pendings
      } finally {
        if (cancelled) return;
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [chatId, hasHydrated]);

  // Initial prompt into empty chat (once)
  useEffect(() => {
    const initialPrompt = (location.state as any)?.initialPrompt as string | undefined;
    if (!hasHydrated) return;
    if (!chatId || !chat) return;
    if (!initialPrompt || sentOnceRef.current) return;
    if ((messages?.length ?? 0) > 0) return;

    sentOnceRef.current = true;
    sendMessage(initialPrompt);
    navigate(location.pathname, { replace: true, state: {} });
  }, [
    hasHydrated,
    chatId,
    chat,
    messages.length,
    location.pathname,
    location.state,
    navigate,
    sendMessage,
  ]);

  // Auto-scroll
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  // Loader until hydration completes
  if (!hasHydrated) {
    return (
      <div className="flex flex-col justify-center items-center h-full bg-gray-50" role="status" aria-live="polite">
        <Loader2 className="h-8 w-8 animate-spin text-teal-600" />
        <p className="mt-2 text-sm text-gray-500">Lädt…</p>
        <span className="sr-only">Inhalt wird geladen</span>
      </div>
    );
  }

  // Not found
  if (!chat) {
    return (
      <div className="flex flex-col items-center justify-center flex-1 bg-gray-100 p-6">
        <AlertTriangle className="h-12 w-12 text-teal-600 mb-4" />
        <h1 className="text-2xl font-bold text-gray-800 mb-2">Chat nicht gefunden</h1>
        <p className="text-gray-600 mb-4 max-w-xs">
          Der Chat mit der ID&nbsp;<span className="font-medium">{chatId}</span>&nbsp;existiert nicht oder wurde entfernt.
        </p>
        <Link to="/chatPage">
          <Button className="bg-teal-600 hover:bg-teal-700 text-white px-4 py-2 rounded-md flex items-center gap-2">
            <ArrowLeft className="h-4 w-4" />
            Zurück zur Übersicht
          </Button>
        </Link>
      </div>
    );
  }

  // Empty chat
  if (messages.length === 0) {
    return (
      <div className="flex flex-col h-full bg-gray-50">
        <WelcomeChatScreen chatId={chat.id} />
        <div className="bg-white border-t border-gray-200">
          <ChatInput chatId={chat.id} name={chat.name} inputValue={inputValue} setInputValue={setInputValue} />
        </div>
      </div>
    );
  }

  // Chat with messages
  return (
    <div className="flex flex-col h-full bg-gray-50">
      {/* Header */}
      <div className="bg-white border-b border-gray-200 py-3 px-4 shadow-sm grid grid-cols-3 items-center">
        <div className="flex items-center">
          <Link to="/chatPage" className="text-teal-600 hover:text-teal-700 flex items-center gap-1 text-sm">
            <ArrowLeft className="h-4 w-4" />
            Übersicht
          </Link>
        </div>
        <h2 className="col-span-1 text-center text-lg font-semibold text-gray-800 truncate">{chat.name ?? "Chat"}</h2>
        <div />
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto p-6 space-y-8 z-10 relative">
        {messages.map((msg, idx) =>
          msg.pending ? (
            <div key={`pending-${msg.timestamp ?? idx}`} className="flex items-center justify-start my-4">
              <FaRobot className="text-teal-400 mr-4 animate-bounce" size={28} />
              <div className="flex items-center">
                {[0, 0.2, 0.4].map((delay, i) => (
                  <span
                    key={i}
                    className="w-3 h-3 bg-teal-400 rounded-full opacity-80 mx-1"
                    style={{ animation: "bounceDot 1.2s infinite", animationDelay: `${delay}s`, transformOrigin: "center" }}
                  />
                ))}
              </div>
              <style>{`
                @keyframes bounceDot {
                  0%, 80%, 100% { transform: scale(1); background-color: #2dd4bf; }
                  40% { transform: scale(1.4); background-color: #14b8a6; }
                }
              `}</style>
            </div>
          ) : (
            <div key={msg.timestamp ?? idx} className={`flex ${msg.sender === "user" ? "justify-end" : "justify-start"}`}>
              <div
                className={
                  msg.sender === "user"
                    ? "relative bg-gradient-to-br from-teal-700 to-cyan-700 text-white font-bold px-6 py-4 rounded-3xl shadow-2xl max-w-[70%] border border-teal-800/40 mb-1 ml-auto"
                    : "relative bg-white text-gray-800 border border-teal-100 px-6 py-4 rounded-3xl shadow max-w-[70%] font-normal mb-1 mr-auto"
                }
              >
                {msg.sender === "user" && (
                  <button
                    onClick={() => setInputValue(msg.text)}
                    className="absolute -top-2 -right-2 bg-white text-teal-600 rounded-full p-1 shadow"
                    title="In Eingabe kopieren"
                  >
                    <ArrowDown size={16} />
                  </button>
                )}

                {/* Assistant bubble */}
                {msg.sender === "assistant" ? (
                  <AssistantMessage
                    text={msg.text}
                    carScreenshotKey={(msg as any)?.carScreenshotKey}
                    dataUrl={(msg as any)?.screenshot_data_url}
                    agentGifKey={(msg as any)?.agent_gif_key}
                    payload={msg.payload as any}
                    onOpenImage={(url) => {
                      setZoomed(false);
                      setLightboxUrl(url);
                    }}
                  />
                ) : (
                  <p className="whitespace-pre-wrap break-words leading-relaxed">{msg.text}</p>
                )}

                <div className={`mt-2 flex text-xs text-gray-400 font-normal ${msg.sender === "user" ? "justify-end" : "justify-start"}`}>
                  <span>{formatTime(msg.timestamp)}</span>
                </div>
              </div>
            </div>
          )
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="bg-white border-t border-gray-200 z-10">
        <ChatInput chatId={chat.id} name={chat.name} inputValue={inputValue} setInputValue={setInputValue} />
      </div>

      {/* Screenshot Lightbox */}
      <Dialog open={!!lightboxUrl} onOpenChange={(open) => setLightboxUrl(open ? lightboxUrl : null)}>
        <DialogContent className="w-[95vw] max-w-[95vw] md:w-[90vw] md:max-w-[90vw] p-0">
          <DialogHeader className="px-4 pt-4 pb-2">
            <DialogTitle>Screenshot</DialogTitle>

            {!!lightboxUrl && (
              <div className="ml-auto flex items-center gap-2">
                <a
                  href={lightboxUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="text-teal-700 hover:underline text-sm flex items-center gap-1"
                  title="In neuem Tab öffnen"
                  onClick={(e) => {
                    e.preventDefault();
                    openImageInNewTabSafe(lightboxUrl!);
                  }}
                >
                  <ExternalLink size={16} /> In neuem Tab
                </a>

                <button
                  type="button"
                  onClick={() => setZoomed((z) => !z)}
                  className="text-xs border rounded px-2 py-1 flex items-center gap-1"
                  title={zoomed ? "Zoom verkleinern" : "Zoom vergrößern"}
                >
                  {zoomed ? <ZoomOut size={16} /> : <ZoomIn size={16} />}
                  {zoomed ? "Zoom out" : "Zoom in"}
                </button>
              </div>
            )}
          </DialogHeader>

          {lightboxUrl && (
            <div className="px-3 pb-3">
              <div className="border rounded bg-black/5">
                <div className="max-h-[88vh] overflow-auto">
                  <img
                    src={lightboxUrl}
                    alt="Screenshot"
                    className={`mx-auto ${zoomed ? "max-w-none" : "max-h-[86vh] w-auto"} object-contain`}
                    style={zoomed ? { cursor: "zoom-out" } : { cursor: "zoom-in" }}
                    onClick={() => setZoomed((z) => !z)}
                  />
                </div>
              </div>
            </div>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

// src/services/htmlDiffService.ts
import type {
  ScrapeSummary,
  DiffJson,
  DiffRequest,
  Label,
  DiffHistoryEntry,
} from "@/types/diff";
import { apiFetch } from "../global";

const API_BASE = import.meta.env.VITE_API_URL;

/**
 * Fetch the list of available labels from the backend.
 * Labels are used to categorize scraping results.
 */
export async function fetchLabels(): Promise<Label[]> {
  const res = await apiFetch(`${API_BASE}/scraper/labels`);
  if (!res.ok) throw new Error("Failed to fetch labels");
  return res.json();
}

/**
 * Fetch all scrape summaries for a given label.
 * Each summary represents a snapshot of scraped content.
 */
export async function fetchScrapesByLabel(
  label: string
): Promise<ScrapeSummary[]> {
  const res = await apiFetch(
    `${API_BASE}/scraper/scrapes-by-label?label=${encodeURIComponent(label)}`
  );
  if (!res.ok)
    throw new Error("Failed to fetch scrapes for label “" + label + "”");
  return res.json();
}

/**
 * Request a diff between two scrape versions (HTML comparison).
 * The payload contains the old and new scrape IDs.
 */
export async function fetchHtmlDiff(payload: DiffRequest): Promise<DiffJson> {
  const res = await apiFetch(`${API_BASE}/scraper/diff-versions`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Server error: ${text}`);
  }
  return res.json();
}

/**
 * Fetch the history of diff requests previously made.
 * Useful for showing past comparisons in the UI.
 */
export async function fetchDiffHistory(): Promise<DiffHistoryEntry[]> {
  const res = await apiFetch(`${API_BASE}/scraper/diff-versions/history`);
  if (!res.ok) throw new Error("Failed to fetch diff history");
  return res.json();
}


/** Calls the backend `/api/medtech/ai-summary` endpoint to generate
 * an AI-based summary of the differences between two HTML versions. */
export async function fetchAiSummary(oldId: string, newId: string): Promise<string> {
  const response = await fetch("http://localhost:8000/api/medtech/ai-summary", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      old_html: "<html>…</html>", // placeholder HTML (backend may ignore if IDs provided)
      new_html: "<html>…</html>",
      old_id: parseInt(oldId, 10), // convert string to int
      new_id: parseInt(newId, 10),
    }),
  });

  // If response is not OK → throw error
  if (!response.ok) {
    throw new Error(`Failed to fetch AI summary: ${response.status}`);
  }
  // Parse JSON response
  const data = await response.json();
  // Return AI summary (or fallback if missing)
  return data.final_report || "Keine KI-Summary vorhanden.";
}

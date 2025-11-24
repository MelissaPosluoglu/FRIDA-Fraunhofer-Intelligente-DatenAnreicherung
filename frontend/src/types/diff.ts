// src/types/diff.ts

/** Metadata for a scraping result */
export interface ScrapeSummary {
  id: number;
  label: string; // scrape label
  url: string; // target URL
  job_name: string; // originating job
  scraped_at: Date; // scrape timestamp
  html_file: string; // filename or path
  content: string; // raw HTML/text content
}

export type Label = string;
export type DiffType = "html" | "text";

/** Diff JSON structure (HTML or text comparison) */
export type DiffJson =
  | {
      fileType: "html";
      oldText: string;
      newText: string;
      oldScreenshot?: string | null;
      newScreenshot?: string | null;
      oldId: string;
      newId: string;
    }
  | {
      fileType: "text";
      oldText: string;
      newText: string;
      oldScreenshot?: string | null;
      newScreenshot?: string | null;
      oldId: string;
      newId: string;
    };

/** Request payload for diff endpoint */
export interface DiffRequest {
  old_id: number;
  new_id: number;
  diff_type: DiffType;
}

/** Single scrape entry */
export interface ScrapeItem {
  id: number;
  html_file: string; // HTML content or file reference
  label: string;
  created_at: string; // ISO timestamp
}

/** Result of AI summary generation */
export interface SummaryResult {
  raw_diffs: string; // raw structured diffs
  final_report: string; // AI-generated summary
}

/** Minimal diff report */
export interface Report {
  fileType: string;
  oldText: string;
  newText: string;
  oldScreenshot: string;
  newScreenshot: string;
}

/** History entry for past diffs */
export interface DiffHistoryEntry {
  id: string;
  old_id: number;
  new_id: number;
  diff_type: string;
  report?: Report;
  raw_diffs?: string;
  label: string;
  timestamp: string;
  final_report?: string;
}

// src/types/scraping.ts

/** UI-friendly scraping task shape */
export interface ScrapingTask {
  name: string;
  id: number; // task ID
  label: string;
  lastError: string; // last run timestamp
  url: string; // target URL
  status: JobStatus; // simplified status
  interval_minutes: number;
}

/** Raw API response for a job */
export interface JobApiResponse {
  id: number;
  name: string;
  label: string;
  url: string;
  status: JobStatus;
  lastError?: string | null;
  interval_minutes: number;
}

export type JobStatus = "PENDING" | "SUCCESS" | "FAILURE";

export interface JobDetails {
  id: number;
  name: string;
  url: string;
  label: string;
  status: JobStatus;
  lastError?: string | null;
  interval_minutes: number;
}

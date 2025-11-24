import { apiFetch } from "../global";

// services/jobService.ts

/**
 * Payload structure required when creating a new scraping job.
 */
export interface JobPayload {
  name: string;                          // Name of the job
  project?: string;                      // Optional project identifier
  label: string;                         // Label to group jobs
  url: string;                           // Target URL to scrape
  interval_minutes: number;              // Scraping interval in minutes
  output_type: "screenshot" | "pdf" | "subpages"; // Output format
}

const API_BASE = import.meta.env.VITE_API_URL;

/**
 * Creates a new scraping job on the backend.
 * - Sends a POST request to `/api/jobs`
 * - Includes authentication credentials
 * - Returns the created job as JSON
 *
 * @param payload - Job configuration data
 * @throws Error if the response is not ok (includes server error detail)
 */
export const createJob = async (payload: JobPayload) => {
  const response = await apiFetch(`${API_BASE}/api/jobs`, {
    method: "POST",
    credentials: "include", // ensures cookies/session are sent
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    // Extract error details from response or fallback to status text
    const errorDetail = (await response.json()).detail || response.statusText;
    throw new Error(errorDetail);
  }

  return response.json();
};

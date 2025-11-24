import type { JobApiResponse, JobDetails } from "@/types/scraping";
import { apiFetch } from "../global";

const BASE_URL = import.meta.env.VITE_API_URL;

/**
 * Fetch all scraping tasks (jobs) from the backend.
 * Returns an array of job objects with their metadata and current status.
 */
export async function fetchScrapingTasks(): Promise<JobApiResponse[]> {
  const res = await apiFetch(`${BASE_URL}/api/jobs/`, {
    credentials: "include", // include cookies/session for authentication
  });
  if (!res.ok) {
    throw new Error(`Error while loading scraping tasks: ${res.status}`);
  }
  return res.json();
}

/**
 * Delete a scraping task (job) by its ID.
 * Sends a DELETE request to the backend.
 */
export async function deleteScrapingTask(id: number): Promise<void> {
  const res = await apiFetch(`${BASE_URL}/api/jobs/${id}`, {
    method: "DELETE",
    credentials: "include", // ensures session/authentication is respected
  });
  if (!res.ok) {
    throw new Error(`Error while deleting the job: ${res.status}`);
  }
}

export async function fetchJobDetails(id: number): Promise<JobDetails> {
  const res = await fetch(`${BASE_URL}/api/jobs/${id}`, {
    headers: { Accept: "application/json" },
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(
      `Failed to load job ${id}: ${res.status} ${res.statusText}${
        text ? ` – ${text}` : ""
      }`
    );
  }
  return res.json();
}

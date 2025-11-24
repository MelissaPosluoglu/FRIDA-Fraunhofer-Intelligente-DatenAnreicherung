// src/hooks/tools/useArchiveEntry.ts
import { useQuery } from "@tanstack/react-query";

export interface ArchiveEntry {
  title: string;
  label: string;
  url: string;
  content?: string;
  entities?: string[][];
  scraped_at: string;
  screenshot?: string; // absoluter oder relativer Pfad
}

const API_BASE = import.meta.env.VITE_API_URL ?? "";

/**
 * Fetch a single archive entry by jobId.
 * - Disabled until a non-null jobId is provided.
 * - Sends cookies (credentials: "include") for session-backed APIs.
 * - Throws a descriptive error on non-2xx responses.
 */

export const useArchiveEntry = (jobId: number | null) =>
  useQuery<ArchiveEntry, Error>({
    queryKey: ["archive-entry", jobId],  // cache key scoped by jobId
    enabled: jobId != null,              // don't run until we have an id
    queryFn: async () => {
      if (jobId == null) throw new Error("jobId fehlt");
      const res = await fetch(`${API_BASE}/api/jobs/archive/${jobId}`, {
        credentials: "include", // include cookies for auth
      });
      if (!res.ok) {
                // Surface server-provided text if available for easier debugging
        const msg = await res.text().catch(() => "");
        throw new Error(`Failed to load archive (${res.status}) ${msg}`);
      }
      return res.json(); // parsed ArchiveEntry
    },
  });


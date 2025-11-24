// src/hooks/medtech/useUrls.ts
import { useQuery } from "@tanstack/react-query";

const BASE_URL = import.meta.env.VITE_API_URL;

/**
 * Fetches the list of available MedTech URLs from the backend and caches
 * the result for 5 minutes to avoid repeated network requests.
 */

export function useMedtechUrls() {
  return useQuery(
    ["medtech", "urls"],  // cache key (namespace + resource)
    () => fetch(`${BASE_URL}/api/medtech/urls`).then((res) => res.json()), // GET endpoint returning JSON
    { staleTime: 1000 * 60 * 5 }
  );
}

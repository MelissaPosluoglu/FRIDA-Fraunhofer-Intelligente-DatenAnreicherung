import { useQuery } from "@tanstack/react-query";
import { fetchDiffHistory } from "@/services/diff/diffVersionsService";
import type { DiffHistoryEntry } from "@/types/diff";

/**
 * useDiffHistory
 * Fetches the server-side history of computed diffs.
 * - Always considered stale (staleTime: 0) so it refetches aggressively.
 * - Refetches on mount and when the window regains focus to stay up-to-date.
 */
export function useDiffHistory() {
 return useQuery<DiffHistoryEntry[], Error>({
    queryKey: ["diffHistory"],   // stable cache key for the diff history list
    queryFn: fetchDiffHistory,   // GET /diff/history (or equivalent)
    staleTime: 0,                // never fresh → eligible for refetch immediately
    refetchOnMount: true,        // fetch again when component mounts
    refetchOnWindowFocus: true,  // fetch when the tab/window gets focus
  });
}

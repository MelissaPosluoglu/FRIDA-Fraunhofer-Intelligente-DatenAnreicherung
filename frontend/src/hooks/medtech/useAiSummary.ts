const BASE_URL = import.meta.env.VITE_API_URL;

interface AiSummaryPayload {
// Raw HTML of the old version
  old_html: string;
  // Raw HTML of the new version
  new_html: string;
  // IDs used by the backend to reference stored scrapes
  old_id: number;
  new_id: number;
}

import { useMutation, useQueryClient } from "@tanstack/react-query";
/**
 * useAiSummary
 * Wraps a POST to the AI-summary endpoint and refreshes related caches.
 */
export function useAiSummary() {
  const queryClient = useQueryClient();

  return useMutation({
    // Send payload to the backend to generate an AI summary
    mutationFn: (payload: AiSummaryPayload) =>
      fetch(`${BASE_URL}/api/medtech/ai-summary`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).then(async (res) => {
        if (!res.ok) throw new Error("Fehler beim Generieren des AI-Reports");
        return res.json(); // Expect JSON response with summary info
      }),

      // After success, prompt any consumers of diff history to refetch
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["diffHistory"] });
    },
  });
}

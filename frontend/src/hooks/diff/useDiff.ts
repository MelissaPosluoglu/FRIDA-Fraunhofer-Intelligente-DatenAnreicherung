// src/hooks/useHtmlDiff.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchLabels,
  fetchScrapesByLabel,
} from "@/services/diff/diffVersionsService";
import type { ScrapeSummary, DiffJson, DiffRequest, Label } from "@/types/diff";
import { toast } from "sonner";
import { fetchHtmlDiff } from "@/services/diff/diffVersionsService";

/* --------------------------- Query Key Constants --------------------------- */
// Namespaced keys keep cache entries organized and avoid collisions.
const LABELS_KEY = ["htmlScrapes", "labels"];
const SCRAPES_KEY = (label: string) => ["htmlScrapes", "byLabel", label];
const HTML_DIFF_KEY = (oldId: number, newId: number) => [
  "htmlDiff",
  oldId,
  newId,
];

/* ------------------------------- Fetch Labels ------------------------------ */
export function useLabels() {
  return useQuery<Label[], Error>({
    queryKey: LABELS_KEY,
    queryFn: fetchLabels,
    staleTime: 0,
    refetchOnMount: "always",
    refetchOnWindowFocus: true,
  });
}

/* --------------------------- Fetch Scrapes by Label ------------------------ */
// Loads scrapes for a specific label. Guarded by `enabled` so we don't run
// until a label is actually provided.
export function useScrapesByLabel(label?: string) {
  return useQuery<ScrapeSummary[], Error>({
    queryKey: SCRAPES_KEY(label!),
    queryFn: () => fetchScrapesByLabel(label!),
    enabled: Boolean(label),
    staleTime: 1000 * 60 * 5,
  });
}

/* --------------------------------- Diff Run -------------------------------- */
// Triggers server-side HTML diff; writes result to cache and bumps history.
export function useHtmlDiffMutation() {
  const queryClient = useQueryClient();

  return useMutation<DiffJson, Error, DiffRequest>({
    mutationFn: (payload) => fetchHtmlDiff(payload),
    onSuccess: (data, { old_id, new_id }) => {
      // Prime the specific diff cache so readers can use useQuery with HTML_DIFF_KEY.
      queryClient.setQueryData(HTML_DIFF_KEY(old_id, new_id), data);
      // Notify any history viewers to refetch.
      queryClient.invalidateQueries({ queryKey: ["diffHistory"] });
      toast.success("Diff computed successfully.");
    },
    onError: (err, vars) => {
      const e: any = err;
      const status: number | undefined =
        e?.response?.status ?? e?.status ?? e?.cause?.status;
      const base = `Diff konnte nicht erstellt werden${
        vars ? ` (${vars.old_id} → ${vars.new_id})` : ""
      }`;

      if (typeof navigator !== "undefined" && !navigator.onLine) {
        toast.error(`${base}: Keine Internetverbindung.`);
      } else if (status === 404) {
        toast.error(
          `${base}: Eine oder beide Versionen wurden nicht gefunden (404).`
        );
      } else if (status === 400) {
        toast.error(`${base}: Ungültige Anfrage – Auswahl/Parameter prüfen.`);
      } else if (status === 422) {
        toast.error(`${base}: Validierung fehlgeschlagen (422).`);
      } else if (status === 409) {
        toast.error(
          `${base}: Konflikt – Daten haben sich inzwischen geändert (409).`
        );
      } else if (status && status >= 500) {
        toast.error(`${base}: Serverfehler (${status}).`);
      } else if (e?.code === "ECONNABORTED" || e?.name === "AbortError") {
        toast.error(`${base}: Zeitüberschreitung.`);
      } else if (e instanceof TypeError) {
        toast.error(`${base}: Netzwerkfehler (evtl. CORS).`);
      } else {
        toast.error(
          `${base}: Unerwarteter Fehler.${
            e?.message ? " " + String(e.message) : ""
          }`
        );
      }
    },
  });
}

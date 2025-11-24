import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { MedtechSite } from "@/types/medtech";

// ─── API BASE URL HELPER ────────────────────────────────────────────────────────
const RAW_BASE = (
  import.meta.env.VITE_API_URL ?? "http://localhost:8000"
).toString();
const BASE_URL = RAW_BASE.replace(/\/+$/, "");
const api = (p: string) => `${BASE_URL}${p.startsWith("/") ? "" : "/"}${p}`;

// Query key used by all medtech-sites hooks
const MEDTECH_KEY = ["medtech-sites"] as const;

// ─── GET ALL SITES ──────────────────────────────────────────────────────────────
export function useMedtechSites() {
  return useQuery({
    queryKey: MEDTECH_KEY,
    queryFn: async () => {
      const res = await fetch(api("/api/medtech-sites/"), {
        credentials: "include",
      });
      if (!res.ok) throw new Error(await res.text());
      const data = (await res.json()) as MedtechSite[];
      return data;
    },
    staleTime: 60_000, // cache data for 1 minute before refetch
  });
}

// ─── CREATE NEW SITE ────────────────────────────────────────────────────────────
export function useCreateMedtechSite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (payload: Omit<MedtechSite, "id">) => {
      const res = await fetch(api("/api/medtech-sites/"), {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      if (!res.ok) throw new Error(await res.text());
      return (await res.json()) as MedtechSite;
    },
    // Invalidate cache so list is refreshed after creation
    onSuccess: () => qc.invalidateQueries({ queryKey: MEDTECH_KEY }),
  });
}

// ─── UPDATE SITE (PATCH) ────────────────────────────────────────────────────────
export function useUpdateMedtechSite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({
      id,
      patch,
    }: {
      id: number;
      patch: Partial<MedtechSite>;
    }) => {
      const res = await fetch(`${BASE_URL}/api/medtech-sites/${id}`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(patch),
      });
      if (!res.ok) throw new Error(await res.text());
      return (await res.json()) as MedtechSite;
    },
    // Refresh list after successful update
    onSuccess: () => qc.invalidateQueries({ queryKey: MEDTECH_KEY }),
  });
}

// ─── DELETE SITE ────────────────────────────────────────────────────────────────
export function useDeleteMedtechSite() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: number) => {
      const res = await fetch(api(`/api/medtech-sites/${id}`), {
        method: "DELETE",
        credentials: "include",
      });
      if (!res.ok) throw new Error(await res.text());
      return true;
    },
    // Refresh list after successful deletion
    onSuccess: () => qc.invalidateQueries({ queryKey: MEDTECH_KEY }),
  });
}

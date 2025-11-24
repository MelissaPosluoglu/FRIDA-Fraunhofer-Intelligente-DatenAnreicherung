// hooks/useScrapingTasks.ts
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  fetchScrapingTasks,
  deleteScrapingTask,
  fetchJobDetails,
} from "@/services/scraping/scrapingService";
import { createJob, type JobPayload } from "@/services/tools/jobService";
import type { ScrapingTask } from "@/types/scraping";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
/**
 * Load all scraping tasks from the API and map raw job responses
 * into the UI-friendly ScrapingTask shape.
 */

export const useScrapingTasks = () => {
  return useQuery<ScrapingTask[], Error>({
    queryKey: ["scraping-tasks"],
    queryFn: async () => {
      const jobs = await fetchScrapingTasks();
      return jobs.map(
        (job): ScrapingTask => ({
          id: job.id,
          name: job.name,
          url: job.url,
          status: job.status,
          lastError: job.lastError || "",
          label: job.label ?? null,
          interval_minutes: job.interval_minutes ?? null,
        })
      );
    },
    // poll while any job is pending
    refetchInterval: (data) =>
      data?.some((t) => t.status === "PENDING") ? 8000 : false,
    staleTime: 0,
    refetchOnWindowFocus: true,
    refetchIntervalInBackground: true,
  });
};
/**
 * Delete a scraping task by id and refresh the list in cache.
 */
export const useDeleteScrapingTask = () => {
  const queryClient = useQueryClient();

  return useMutation<void, Error, number>({
    mutationFn: (id: number) => deleteScrapingTask(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["scraping-tasks"] }); // refetch list
      toast.success("Job erfolgreich gelöscht");
    },
    onError: (error: Error) => {
      toast.error(error.message || "Fehler beim Löschen");
    },
  });
};

/**
 * Create a new scraping task, then refresh the list and navigate to overview.
 */
export const useCreateScrapingTask = () => {
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  return useMutation<ScrapingTask, Error, JobPayload>({
    mutationFn: (payload: JobPayload) => createJob(payload),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ["scraping-tasks"] });
      toast.success(
        `Scraping Job mit Name ${res.name} und Id ${res.id} war erfolgreich erstellt !`,
        {
          action: {
            label: "Overview",
            onClick: () => navigate(`/tools/overview`),
          },
        }
      );
    },
    onError: (error: Error) => {
      toast.error(error.message || "Fehler beim Erstellen");
    },
  });
};

/**
 * Load authoritative details for a single job (status, lastRun, lastError).
 * Pass the selected job id; the query runs only when id != null.
 */
export function useJobDetails(id: number | null) {
  return useQuery({
    queryKey: ["job", id],
    queryFn: () => fetchJobDetails(id as number),
    enabled: id != null,
    staleTime: 10_000,
  });
}

// src/pages/ScrapingOverviewPage.tsx

import { useState, useEffect, useMemo } from "react";
import { useSearchParams, useNavigate } from "react-router-dom";
import {
  useScrapingTasks,
  useDeleteScrapingTask,
} from "@/hooks/tools/useScrapingTasks";
import { useArchiveEntry } from "@/hooks/tools/useArchiveEntry";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogOverlay,
} from "@/components/ui/dialog";
import {
  AlertDialog,
  AlertDialogTrigger,
  AlertDialogContent,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogCancel,
  AlertDialogAction,
} from "@/components/ui/alert-dialog";
import {
  Loader2,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Image as ImageIcon,
  TriangleAlert,
} from "lucide-react";

// Base API URL from environment variables
const API_BASE = import.meta.env.VITE_API_URL ?? "";

/** Normalize screenshot URLs (http(s), protocol-less, host:port, relative) */
function normalizeScreenshotUrl(u?: string) {
  if (!u) return "";
  if (/^(https?:|data:)/i.test(u)) return u;
  if (u.startsWith("//")) return window.location.protocol + u;
  if (/^[a-z0-9.-]+:\d+\//i.test(u)) return `http://${u}`;
  return `${API_BASE}${u.startsWith("/") ? u : `/${u}`}`;
}

export default function ScrapingOverviewPage() {
  const navigate = useNavigate();

  // Which job is opened in the dialog
  const [selectedJobId, setSelectedJobId] = useState<number | null>(null);
  const [detailsOpen, setDetailsOpen] = useState(false);

  // Collapsible sections inside the dialog (compact by default)
  const [showError, setShowError] = useState(false);
  const [showScreenshot, setShowScreenshot] = useState(false);

  // Jobs table (hook can poll while any job is PENDING)
  const {
    data: tasks,
    isLoading,
    isError,
    error,
    refetch,
  } = useScrapingTasks();
  const { mutate: deleteTask } = useDeleteScrapingTask();

  // Resolve the selected task from the list
  const selectedTask = useMemo(
    () => tasks?.find((t) => t.id === selectedJobId) ?? null,
    [tasks, selectedJobId]
  );

  // Simple flags from the selected task
  const hasJobError = (selectedTask?.lastError ?? "").trim().length > 0;
  const isSuccess = selectedTask?.status === "SUCCESS";

  // Only load archive **while dialog is open & job succeeded & no error**
  const shouldLoadArchive =
    detailsOpen && selectedJobId != null && isSuccess && !hasJobError;

  const archive = useArchiveEntry(shouldLoadArchive ? selectedJobId : null);

  // Deep-link highlight via ?open=<id>
  const [searchParams] = useSearchParams();
  const openId = searchParams.get("open");
  useEffect(() => {
    if (!openId || !tasks?.length) return;
    const el = document.querySelector<HTMLElement>(
      `[data-job-row="${openId}"]`
    );
    if (el) el.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [openId, tasks]);

  // Delete
  const handleDelete = (id: number) => deleteTask(id);

  // Open details
  const openDetails = (jobId: number) => {
    setSelectedJobId(jobId);
    setShowError(false);
    setShowScreenshot(false);
    setDetailsOpen(true);
    // ensure fresh list (so pending flips promptly)
    refetch();
  };

  // Status badge component
  const StatusPill = ({ status }: { status: string | undefined }) => {
    if (status === "SUCCESS") {
      return (
        <span className="inline-flex items-center rounded-full bg-green-100 px-2.5 py-0.5 text-xs font-semibold text-green-800">
          Success
        </span>
      );
    }
    if (status === "FAILURE") {
      return (
        <span className="inline-flex items-center rounded-full bg-red-100 px-2.5 py-0.5 text-xs font-semibold text-red-800">
          Failed
        </span>
      );
    }
    return (
      <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-semibold text-gray-800">
        Pending
      </span>
    );
  };

  return (
    <div className="min-h-screen bg-white px-4 sm:px-6 md:px-20 py-16 font-figtree text-gray-800">
      {/* Header */}
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-4xl font-bold text-[#3A9E8F]">
          🗂️ Scraping Overview
        </h1>

        {/* Green arrow back (navigate -1) */}
        <button
          onClick={() => navigate(-1)}
          className="inline-flex items-center gap-2 rounded-xl border border-teal-200 bg-teal-50 px-3 py-2 text-sm font-medium text-teal-700 hover:bg-teal-100 focus:outline-none focus:ring-2 focus:ring-teal-400"
        >
          <ArrowLeft className="h-4 w-4" />
          Back
        </button>
      </div>

      {/* Loading */}
      {isLoading && (
        <div className="flex justify-center py-20">
          <Loader2 className="h-6 w-6 animate-spin text-[#3A9E8F]" />
        </div>
      )}

      {/* Error */}
      {isError && <div className="text-red-600">Error: {error.message}</div>}

      {/* Table */}
      {!isLoading && tasks && (
        <table className="w-full border-collapse table-auto">
          <thead className="bg-gray-100">
            <tr>
              <th className="px-4 py-2 text-left">Configured Name</th>
              <th className="px-4 py-2 text-left">URL</th>
              <th className="px-4 py-2 text-left">Status</th>
              <th className="px-4 py-2 text-left">Actions</th>
            </tr>
          </thead>
          <tbody>
            {tasks.length === 0 ? (
              <tr>
                <td colSpan={5} className="text-center py-6 text-gray-500">
                  No jobs found.
                </td>
              </tr>
            ) : (
              tasks.map((t) => (
                <tr
                  key={t.id}
                  data-job-row={t.id}
                  className={`border-t hover:bg-gray-50 ${
                    openId === String(t.id) ? "row-highlight" : ""
                  }`}
                >
                  <td className="px-4 py-3">{t.name ?? "—"}</td>

                  <td className="px-4 py-3 break-words">
                    <a
                      href={t.url}
                      className="text-teal-600 hover:underline break-all"
                      target="_blank"
                      rel="noreferrer"
                    >
                      {t.url}
                    </a>
                  </td>

                  <td className="px-4 py-3">
                    <StatusPill status={t.status} />
                  </td>

                  <td className="px-4 py-3 space-x-4">
                    <button
                      onClick={() => openDetails(t.id)}
                      className="text-[#3A9E8F] hover:underline"
                    >
                      Details →
                    </button>

                    <AlertDialog>
                      <AlertDialogTrigger asChild>
                        <button className="text-red-600 hover:underline">
                          Löschen
                        </button>
                      </AlertDialogTrigger>
                      <AlertDialogContent>
                        <AlertDialogHeader>
                          <AlertDialogTitle>Bist du sicher?</AlertDialogTitle>
                          <AlertDialogDescription>
                            Dieser Job wird dauerhaft gelöscht. Diese Aktion
                            kann nicht rückgängig gemacht werden.
                          </AlertDialogDescription>
                        </AlertDialogHeader>
                        <AlertDialogFooter>
                          <AlertDialogCancel>Abbrechen</AlertDialogCancel>
                          <AlertDialogAction onClick={() => handleDelete(t.id)}>
                            Löschen
                          </AlertDialogAction>
                        </AlertDialogFooter>
                      </AlertDialogContent>
                    </AlertDialog>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      )}

      {/* Details dialog */}
      <Dialog
        open={detailsOpen}
        onOpenChange={(open) => {
          // Kill flicker: unmount content by clearing selection BEFORE close
          if (!open) {
            setShowError(false);
            setShowScreenshot(false);
            setSelectedJobId(null); // also stops archive fetching via shouldLoadArchive
          }
          setDetailsOpen(open);
        }}
      >
        {/* Polished overlay: subtle blur + tint */}
        <DialogOverlay className="fixed inset-0 bg-black/30 backdrop-blur-[2px]" />

        {detailsOpen && (
          <DialogContent
            className="
              w-[96vw] sm:max-w-[1100px]
              max-h-[82vh] overflow-hidden
              rounded-2xl border border-teal-100 shadow-2xl
              bg-white
              data-[state=open]:animate-in data-[state=open]:fade-in-0 data-[state=open]:zoom-in-95
              data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=closed]:zoom-out-95
            "
          >
            {/* Gradient header with badge */}
            <DialogHeader className="pb-0">
              <div className="rounded-t-2xl -mt-2 -mx-2 px-6 py-5 bg-gradient-to-r from-[#0f766e] via-[#14b8a6] to-[#2dd4bf] text-white">
                <div className="flex items-center justify-between">
                  <DialogTitle className="text-lg sm:text-xl font-semibold tracking-tight">
                    {selectedTask?.name ?? "Scraped Details"}
                  </DialogTitle>
                  <StatusPill status={selectedTask?.status} />
                </div>
              </div>
            </DialogHeader>

            {/* Body */}
            <div className="max-h-[70vh] overflow-y-auto p-4 sm:p-6">
              {/* Spinner only if open and row not yet resolved */}
              {detailsOpen && selectedJobId != null && !selectedTask && (
                <div className="flex justify-center py-10">
                  <Loader2 className="h-6 w-6 animate-spin text-[#3A9E8F]" />
                </div>
              )}

              {/* Content when we resolved the selected job */}
              {selectedTask && (
                <div className="space-y-6 text-sm">
                  {(() => {
                    const a = archive.data;

                    const displayUrl = (
                      a?.url ||
                      selectedTask.url ||
                      ""
                    ).trim();
                    const displayTitle = (a?.title || "").trim();
                    const displayLabel = (a?.label || "").trim();
                    const jobName = (selectedTask.name || "").trim();

                    const showTitle = displayTitle && displayTitle !== jobName;
                    const showLabel =
                      displayLabel &&
                      displayLabel !== jobName &&
                      displayLabel !== displayTitle;

                    const scrapedAt = a?.scraped_at
                      ? new Date(a.scraped_at).toLocaleString("de-DE", {
                          timeZone: "Europe/Berlin",
                        })
                      : null;

                    const hasErr =
                      (selectedTask.lastError ?? "").trim().length > 0;
                    const succeeded =
                      selectedTask.status === "SUCCESS" && !hasErr;

                    return (
                      <>
                        {/* Meta card */}
                        <section className="rounded-xl border border-gray-200 bg-white/70 shadow-sm">
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-x-6 gap-y-3 p-5">
                            <div>
                              <div className="text-xs text-gray-500">URL</div>
                              {displayUrl ? (
                                <a
                                  href={displayUrl}
                                  className="text-teal-700 underline break-all"
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  {displayUrl}
                                </a>
                              ) : (
                                <div className="text-gray-500">—</div>
                              )}
                            </div>
                            <div>
                              <div className="text-xs text-gray-500">
                                Interval
                              </div>
                              <div className="font-medium">
                                {selectedTask.interval_minutes} min
                              </div>
                            </div>

                            {showTitle && (
                              <div>
                                <div className="text-xs text-gray-500">
                                  Configured Job Title
                                </div>
                                <div className="font-medium">
                                  {displayTitle}
                                </div>
                              </div>
                            )}

                            {showLabel && (
                              <div>
                                <div className="text-xs text-gray-500">
                                  Label
                                </div>
                                <div className="font-medium">
                                  {displayLabel}
                                </div>
                              </div>
                            )}

                            {scrapedAt && (
                              <div>
                                <div className="text-xs text-gray-500">
                                  Scraped At
                                </div>
                                <div className="font-medium">{scrapedAt}</div>
                              </div>
                            )}
                          </div>
                        </section>

                        {/* Error card (collapsed by default) */}
                        {hasErr && (
                          <section className="rounded-xl border border-red-200 bg-red-50/60 shadow-sm overflow-hidden">
                            <button
                              type="button"
                              onClick={() => setShowError((v) => !v)}
                              className="w-full flex items-center justify-between px-5 py-3 text-red-900"
                            >
                              <span className="inline-flex items-center gap-2 font-semibold">
                                <TriangleAlert className="h-4 w-4" />
                                Fehlerdetails
                              </span>
                              {showError ? (
                                <ChevronUp className="h-4 w-4" />
                              ) : (
                                <ChevronDown className="h-4 w-4" />
                              )}
                            </button>

                            {showError && (
                              <div className="px-5 pb-4">
                                <pre className="overflow-auto text-xs leading-relaxed whitespace-pre-wrap font-mono max-h-[45vh] p-3 bg-white rounded-lg border">
                                  {selectedTask.lastError}
                                </pre>
                              </div>
                            )}
                          </section>
                        )}

                        {/* Success card */}
                        {succeeded && (
                          <section className="space-y-4">
                            {/* Archive loading / error */}
                            {archive.isLoading && (
                              <div className="flex justify-center py-10">
                                <Loader2 className="h-6 w-6 animate-spin text-[#3A9E8F]" />
                              </div>
                            )}

                            {archive.isError && (
                              <div className="text-red-600 text-sm">
                                Error:{" "}
                                {archive.error?.message ?? "Unbekannter Fehler"}
                              </div>
                            )}

                            {/* Screenshot (collapsed by default) */}
                            {archive.data?.screenshot && (
                              <div className="rounded-xl border border-gray-200 bg-white/70 shadow-sm overflow-hidden">
                                <button
                                  type="button"
                                  onClick={() => setShowScreenshot((v) => !v)}
                                  className="w-full flex items-center justify-between px-5 py-3"
                                >
                                  <span className="inline-flex items-center gap-2 font-semibold text-gray-700">
                                    <ImageIcon className="h-4 w-4" />
                                    Screenshot (Vorschau)
                                  </span>
                                  {showScreenshot ? (
                                    <ChevronUp className="h-4 w-4" />
                                  ) : (
                                    <ChevronDown className="h-4 w-4" />
                                  )}
                                </button>

                                {showScreenshot && (
                                  <div className="px-5 pb-5">
                                    <div className="rounded-lg border bg-white max-h-[60vh] overflow-auto">
                                      <img
                                        src={normalizeScreenshotUrl(
                                          archive.data.screenshot
                                        )}
                                        alt="Screenshot"
                                        className="w-full h-auto"
                                        loading="lazy"
                                        onError={(e) => {
                                          const el =
                                            document.createElement("div");
                                          el.className =
                                            "text-xs text-muted-foreground p-3";
                                          el.innerText =
                                            "Screenshot nicht erreichbar.";
                                          (
                                            e.currentTarget as HTMLImageElement
                                          ).replaceWith(el);
                                        }}
                                      />
                                    </div>
                                  </div>
                                )}
                              </div>
                            )}

                            {/* If no archive content beyond screenshot, show a small note */}
                            {!archive.isLoading && !archive.data && (
                              <div className="text-xs text-gray-500">
                                Keine Archivdaten gefunden.
                              </div>
                            )}
                          </section>
                        )}

                        {/* Pending state */}
                        {!hasErr && selectedTask.status === "PENDING" && (
                          <div className="text-xs text-gray-500">
                            Dieser Job läuft noch oder hat noch keine
                            Ergebnisse.
                          </div>
                        )}
                      </>
                    );
                  })()}
                </div>
              )}
            </div>
          </DialogContent>
        )}
      </Dialog>
    </div>
  );
}

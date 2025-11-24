/* eslint-disable @typescript-eslint/no-unused-vars */
/* eslint-disable @typescript-eslint/no-explicit-any */
import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { format } from "date-fns";
import { toZonedTime } from "date-fns-tz";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import {
  useCreateMedtechSite,
  useDeleteMedtechSite,
  useMedtechSites,
  useUpdateMedtechSite,
} from "@/hooks/medtech/medtechSites";
import { useCreateScrapingTask } from "@/hooks/tools/useScrapingTasks";

import {
  useLabels,
  useScrapesByLabel,
  useHtmlDiffMutation,
} from "@/hooks/diff/useDiff";
import { useDiffHistory } from "@/hooks/diff/useDiffHistory";
import { useFDAWarningLetters } from "@/hooks/medtech/useFDAWarningLetters";

import WarningLettersTable from "@/components/medtech/WarningLettersTable";
import FDAWarningLetterForm from "@/components/medtech/FDAWarningLetterForm";
import VersionSelector from "@/components/diff/VersionSelector";
import { DiffDisplay } from "@/components/diff/DiffDisplay";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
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
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";

import {
  Plus,
  Trash2,
  Play,
  Pencil,
  Check,
  X,
  Search,
  Tag,
  GitCompare,
  History,
  Code,
  Loader2,
  Sparkles,
  FileText,
  Lock,
} from "lucide-react";

/* --------------------------------------------------------------------------
   Types
--------------------------------------------------------------------------- */
type MedtechSite = {
  id: number;
  name: string;
  topic: string;
  url: string;
  label: string; // REQUIRED kebab-case
};

type OutputType = "screenshot" | "pdf" | "subpages";

/* --------------------------------------------------------------------------
   Helpers
--------------------------------------------------------------------------- */
const LABEL_RE = /^[a-z0-9]+(?:-[a-z0-9]+)*$/; // kebab-case

function validateLabelOrToast(label: string): boolean {
  const l = label.trim();
  if (!l) {
    toast.error("Label ist erforderlich.");
    return false;
  }
  if (!LABEL_RE.test(l)) {
    toast.error(
      "Ungültiges Label. Verwende nur Kleinbuchstaben, Ziffern und Bindestriche (kebab-case)."
    );
    return false;
  }
  return true;
}

const markdownComponents = {
  h1: ({ ...props }) => (
    <h1 className="text-2xl font-bold mb-4 mt-6" {...props} />
  ),
  h2: ({ ...props }) => (
    <h2 className="text-xl font-bold mb-3 mt-5" {...props} />
  ),
  h3: ({ ...props }) => (
    <h3 className="text-lg font-bold mb-2 mt-4" {...props} />
  ),
  p: ({ ...props }) => <p className="mb-4 leading-relaxed" {...props} />,
  ul: ({ ...props }) => <ul className="list-disc pl-5 mb-4" {...props} />,
  li: ({ ...props }) => <li className="mb-2" {...props} />,
  strong: ({ ...props }) => <strong className="font-semibold" {...props} />,
};

const parseMaybeJson = (val: any) => {
  if (typeof val === "string") {
    try {
      return JSON.parse(val);
    } catch {
      return val;
    }
  }
  return val;
};

const escapeMd = (s = "") => s.replace(/[\\_*~`>|]/g, (m) => "\\" + m);

function diffsToMarkdown(raw: any): string {
  const diffs = parseMaybeJson(raw);
  if (!Array.isArray(diffs)) {
    if (typeof diffs === "string") return diffs || "None.";
    return `~~~json\n${JSON.stringify(diffs ?? {}, null, 2)}\n~~~`;
  }

  const added: string[] = [];
  const removed: string[] = [];
  const modified: string[] = [];

  for (const ch of diffs) {
    switch (ch?.typ) {
      case "ADDED": {
        const el = ch.element ?? {};
        added.push(
          `- In **${escapeMd(el.kontext || "N/A")}**: "${escapeMd(
            el.original_text ?? el.text ?? ""
          )}"`
        );
        break;
      }
      case "REMOVED": {
        const el = ch.element ?? {};
        removed.push(
          `- From **${escapeMd(el.kontext || "N/A")}**: "${escapeMd(
            el.original_text ?? el.text ?? ""
          )}"`
        );
        break;
      }
      case "MODIFIED": {
        const oldEl = ch.alt ?? {};
        const newEl = ch.neu ?? {};
        modified.push(
          `- In **${escapeMd(
            oldEl.kontext || "N/A"
          )}**:\n  - **OLD:** "${escapeMd(
            oldEl.original_text ?? oldEl.text ?? ""
          )}"\n  - **NEW:** "${escapeMd(
            newEl.original_text ?? newEl.text ?? ""
          )}"`
        );
        break;
      }
      default:
        break;
    }
  }

  const section = (title: string, items: string[]) =>
    `### ${title}\n${items.length ? items.join("\n") : "None."}`;

  return [
    section("Added Content", added),
    section("Removed Content", removed),
    section("Modified Content", modified),
  ].join("\n\n");
}

// MinIO base from env (for screenshots in diff section)
const MINIO_BASE = (import.meta as any).env?.VITE_MINIO_URL?.replace(
  /\/+$/,
  ""
) as string;

function screenshotUrl(name?: string | null): string {
  return `${MINIO_BASE}/webscraper-screenshots/${name}`;
}
function resolveScreenshotSrc(val?: string | null): string {
  if (!val) return "";
  if (/^(data:|https?:\/\/)/i.test(val)) return val;
  return screenshotUrl(val);
}

/* --------------------------------------------------------------------------
   Configurator Modal (Label + URL locked; Project from Topic)
   NOTE: now accepts onCreated(label) to notify parent after confirmation.
--------------------------------------------------------------------------- */
function ConfiguratorModal({
  open,
  onOpenChange,
  label,
  url,
  defaultJobName,
  project,
  onCreated,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  label: string;
  url: string;
  defaultJobName: string;
  project?: string;
  onCreated?: (label: string) => void; // 🔔 NEW: parent hook
}) {
  const { mutate, isPending } = useCreateScrapingTask();
  const [jobName, setJobName] = useState(defaultJobName);
  const [intervalMinutes, setIntervalMinutes] = useState<number>(60);
  const [outputType, setOutputType] = useState<OutputType>("screenshot");

  useEffect(() => {
    if (open) {
      setJobName(defaultJobName);
      setIntervalMinutes(60);
      setOutputType("screenshot");
    }
  }, [open, defaultJobName]);

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!jobName.trim()) {
      toast.error("Job-Name ist erforderlich.");
      return;
    }
    mutate(
      {
        name: jobName.trim(),
        project: project || undefined, // prefill with Topic
        label, // LOCKED
        url, // LOCKED
        interval_minutes: intervalMinutes,
        output_type: outputType,
      },
      {
        onSuccess: () => {
          onOpenChange(false);
          onCreated?.(label);
        },
      }
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[640px]">
        <DialogHeader className="p-0 space-y-2">
          <DialogTitle className="text-4xl md:text-1xl font-bold text-[#3A9E8F] flex items-center gap-3">
            <span className="text-5xl">⚙️</span> Scraping Job konfigurieren
          </DialogTitle>

          {/* Short “Wichtig” note appears here per requirements */}
          <DialogDescription className="mt-1">
            <span className="inline-flex items-center gap-2 rounded-full bg-amber-50 px-3 py-1.5 text-amber-800 ring-1 ring-amber-200">
              <Tag className="h-4 w-4" />
              <span className="font-semibold">Wichtig:</span>
              <span className="font-medium">
                Das Label verknüpft alle künftigen Scrapes.
              </span>
            </span>
          </DialogDescription>
        </DialogHeader>

        <form onSubmit={onSubmit} className="space-y-6">
          {/* LOCKED fields */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">
                Label (fix)
              </label>
              <div className="flex items-center gap-2">
                <input
                  value={label}
                  disabled
                  className="w-full border rounded-md p-2 bg-gray-100 text-gray-600"
                />
                <Lock className="h-4 w-4 text-gray-400" />
              </div>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">
                URL (fix)
              </label>
              <div className="flex items-center gap-2">
                <input
                  value={url}
                  disabled
                  className="w-full border rounded-md p-2 bg-gray-100 text-gray-600"
                />
                <Lock className="h-4 w-4 text-gray-400" />
              </div>
            </div>
          </div>

          {/* Editable fields */}
          <div>
            <label className="block text-sm font-medium mb-1">Job-Name</label>
            <input
              value={jobName}
              onChange={(e) => setJobName(e.target.value)}
              className="w-full border rounded-md p-2"
              placeholder="z. B. 'IFU-Monitoring Nachtlauf'"
            />
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium mb-1">
                Intervall
              </label>
              <select
                value={intervalMinutes}
                onChange={(e) => setIntervalMinutes(Number(e.target.value))}
                className="w-full border rounded-md p-2"
              >
                <option value={1}>1 Minute</option>
                <option value={5}>5 Minuten</option>
                <option value={15}>15 Minuten</option>
                <option value={30}>30 Minuten</option>
                <option value={60}>1 Stunde</option>
                <option value={120}>2 Stunden</option>
                <option value={360}>6 Stunden</option>
                <option value={720}>12 Stunden</option>
                <option value={1440}>1 Tag</option>
                <option value={10080}>1 Woche</option>
              </select>
            </div>
            <div>
              <label className="block text-sm font-medium mb-1">
                Ausgabe-Typ
              </label>
              <div className="flex gap-6 items-center h-10">
                {(["screenshot", "pdf", "subpages"] as OutputType[]).map(
                  (type) => (
                    <label
                      key={type}
                      className="flex items-center gap-2 text-sm"
                    >
                      <input
                        type="radio"
                        value={type}
                        checked={outputType === type}
                        onChange={() => setOutputType(type)}
                        className="h-4 w-4 accent-teal-600"
                      />
                      {type}
                    </label>
                  )
                )}
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-3">
            <Button
              variant="outline"
              type="button"
              onClick={() => onOpenChange(false)}
            >
              Abbrechen
            </Button>
            <Button type="submit" disabled={isPending}>
              {isPending ? "Speichern…" : "Job speichern"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/* --------------------------------------------------------------------------
   Compare Modal (NEW)
   - Replaces the on-page Diff Viewer card
   - Opens after job confirmation OR via table button
   - Label is prefilled and locked to the chosen/just-scraped label
--------------------------------------------------------------------------- */
function CompareModal({
  open,
  onOpenChange,
  label,
  diffType,
  setDiffType,
  scrapes,
  scrapesLoading,
  scrapesError,
  oldId,
  setOldId,
  newId,
  setNewId,
  onCompare,
}: {
  open: boolean;
  onOpenChange: (v: boolean) => void;
  label: string | undefined;
  diffType: "html" | "text";
  setDiffType: (t: "html" | "text") => void;
  scrapes: any[] | undefined;
  scrapesLoading: boolean;
  scrapesError: boolean;
  oldId: number | undefined;
  setOldId: (v: number | undefined) => void;
  newId: number | undefined;
  setNewId: (v: number | undefined) => void;
  onCompare: () => Promise<void>;
}) {
  const [localBusy, setLocalBusy] = useState(false);

  const handleCompareClick = async () => {
    if (!oldId || !newId) return;
    setLocalBusy(true);
    await onCompare();
    setLocalBusy(false);
    onOpenChange(false); // Close modal after launching comparison
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[920px]">
        {/* Decorative header with same vibe as previous card */}
        <div className="rounded-xl overflow-hidden bg-gradient-to-br from-[#0c6d5f] via-[#1aae98] to-[#81f1e1] shadow-xl">
          <div className="px-5 py-4 border-b-2 border-[#3A9E8F]">
            <DialogTitle className="text-xl font-semibold text-white flex items-center gap-3">
              <GitCompare className="h-5 w-5" /> Compare Versions — Label & zwei
              Versionen wählen
            </DialogTitle>
            <DialogDescription className="text-white/80 pt-1">
              Vergleiche HTML- oder Textänderungen einer Webseite.
            </DialogDescription>
          </div>

          {/* Body */}
          <div className="p-6 bg-white">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-10 items-center">
              <div className="space-y-7">
                {/* Label (locked) */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-[#2e8c7f]">
                    Label
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      value={label ?? "—"}
                      disabled
                      className="w-full h-11 bg-gray-100 border-2 border-[#3A9E8F] rounded-lg shadow-sm px-3 text-gray-700"
                    />
                    <Lock className="h-4 w-4 text-gray-400" />
                  </div>
                </div>

                {/* Old Version */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-[#2e8c7f]">
                    Old Version
                  </label>
                  <VersionSelector
                    items={scrapes || []}
                    value={oldId}
                    onChange={(v) => setOldId(v || undefined)}
                    disabled={!label || scrapesLoading || !!scrapesError}
                  />
                </div>

                {/* New Version */}
                <div className="space-y-2">
                  <label className="block text-sm font-medium text-[#2e8c7f]">
                    New Version
                  </label>
                  <VersionSelector
                    items={scrapes || []}
                    value={newId}
                    onChange={(v) => setNewId(v || undefined)}
                    disabled={!label || scrapesLoading || !!scrapesError}
                  />
                </div>

                {/* Comparison type */}
                <div className="space-y-3">
                  <label className="block text-sm font-medium text-[#2e8c7f]">
                    Comparison Type
                  </label>
                  <Select
                    value={diffType}
                    onValueChange={(val) => setDiffType(val as "html" | "text")}
                  >
                    <SelectTrigger className="w-full h-11 bg-white border-2 border-[#3A9E8F] rounded-lg shadow-md">
                      <SelectValue
                        placeholder="Select type"
                        className="text-[#207c73]"
                      />
                    </SelectTrigger>
                    <SelectContent className="max-h-60 overflow-auto bg-white border-2 border-[#3A9E8F] rounded-lg shadow-lg">
                      <SelectItem
                        value="html"
                        className="flex items-center gap-2"
                      >
                        <Code className="h-4 w-4" /> HTML
                      </SelectItem>
                      <SelectItem
                        value="text"
                        className="flex items-center gap-2"
                      >
                        <FileText className="h-4 w-4" /> Text
                      </SelectItem>
                    </SelectContent>
                  </Select>
                </div>

                {/* Call to action */}
                <div className="flex justify-center lg:justify-start pt-3">
                  <Button
                    type="button"
                    onClick={handleCompareClick}
                    disabled={
                      localBusy ||
                      !oldId ||
                      !newId ||
                      scrapesLoading ||
                      !!scrapesError
                    }
                    className="w-60 bg-gradient-to-r from-[#29BBA4] via-[#3AAE9C] to-[#207C73] hover:from-[#3AAE9C] hover:to-[#29BBA4] text-white font-semibold py-3 rounded-lg shadow-lg transition-all duration-300 flex items-center gap-2"
                  >
                    {localBusy ? (
                      <Loader2 className="animate-spin h-4 w-4" />
                    ) : (
                      <GitCompare className="h-4 w-4" />
                    )}
                    {localBusy ? "Comparing…" : "Compare Versions"}
                  </Button>
                </div>
              </div>

              {/* Right-side illustration keeps the same feel */}
              <div className="flex flex-col justify-center items-center space-y-5">
                <div className="relative">
                  <img
                    src={
                      diffType === "text"
                        ? "/images/text-diff.png"
                        : "/images/html-diff.png"
                    }
                    alt="Diff illustration"
                    className="max-w-full rounded-lg shadow-lg"
                  />
                  <div className="absolute inset-0 bg-gradient-to-t from-black/20 to-transparent rounded-lg" />
                </div>
                <div className="text-center space-y-3">
                  <h3 className="text-base font-semibold text-[#2e8c7f] flex items-center justify-center gap-2">
                    {diffType === "html" ? (
                      <>
                        <Code className="h-4 w-4" /> HTML Comparison
                      </>
                    ) : (
                      <>
                        <FileText className="h-4 w-4" /> Text Comparison
                      </>
                    )}
                  </h3>
                  <p className="text-sm text-gray-600">
                    {diffType === "html"
                      ? "Compare HTML structure and content with syntax highlighting"
                      : "Compare plain text content with line-by-line differences"}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

/* --------------------------------------------------------------------------
   Main Page
--------------------------------------------------------------------------- */
export default function MedTechPage() {
  const enableTimerRef = useRef<number | null>(null);
  useEffect(
    () => () => {
      if (enableTimerRef.current) clearTimeout(enableTimerRef.current);
    },
    []
  );

  const queryClient = useQueryClient();

  /* ---------------- DB Sites (Label required) ---------------- */
  const { data: sitesData, isLoading, isError } = useMedtechSites();
  const sites = useMemo<MedtechSite[]>(() => sitesData ?? [], [sitesData]);

  const createSite = useCreateMedtechSite();
  const updateSite = useUpdateMedtechSite();
  const deleteSite = useDeleteMedtechSite();

  // Labels known to the Diff service (arrives only after first scrape)
  const {
    data: allLabels,
    isLoading: labelsLoading,
    isError: labelsError,
    refetch: refetchLabels,
  } = useLabels();

  const labelsList = (allLabels as string[]) ?? [];

  // ✅ NEW: UI-level enablement of Compare after a job is created
  // We track labels that were just configured for scraping in this session
  // so their "Compare Versions" button becomes enabled immediately.
  const [justEnabledLabels, setJustEnabledLabels] = useState<Set<string>>(
    new Set()
  );

  type SortKey = "topic" | "name" | "url" | "label";
  const [sortBy, setSortBy] = useState<SortKey>("topic");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");
  const [filters, setFilters] = useState({
    topic: "",
    name: "",
    url: "",
    label: "",
  });

  function toggleSort(key: SortKey) {
    setSortBy(key);
    setSortDir((prev) =>
      key === sortBy ? (prev === "asc" ? "desc" : "asc") : "asc"
    );
  }
  function setFilter<K extends keyof typeof filters>(key: K, val: string) {
    setFilters((f) => ({ ...f, [key]: val }));
  }

  const visibleRows = useMemo(() => {
    const norm = (v?: string | null) => (v ?? "").toLowerCase();
    let data_ = sites.filter(
      (r) =>
        norm(r.topic).includes(filters.topic.toLowerCase()) &&
        norm(r.name).includes(filters.name.toLowerCase()) &&
        norm(r.url).includes(filters.url.toLowerCase()) &&
        norm(r.label).includes(filters.label.toLowerCase())
    );

    const getVal = (row: MedtechSite, key: SortKey) => {
      const v = (row as any)[key];
      return (v ?? "").toString().toLowerCase();
    };

    data_.sort((a, b) => {
      const A = getVal(a, sortBy);
      const B = getVal(b, sortBy);
      if (A < B) return sortDir === "asc" ? -1 : 1;
      if (A > B) return sortDir === "asc" ? 1 : -1;
      return 0;
    });

    return data_;
  }, [sites, filters, sortBy, sortDir]);

  // Add Modal state
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [newName, setNewName] = useState("");
  const [newTopic, setNewTopic] = useState("");
  const [newUrl, setNewUrl] = useState("");
  const [newLabel, setNewLabel] = useState("");

  function resetNewForm() {
    setNewName("");
    setNewTopic("");
    setNewUrl("");
    setNewLabel("");
  }
  async function handleAdd() {
    if (!newName.trim() || !newTopic.trim() || !newUrl.trim()) {
      toast.error("Bitte Name, Themenbereich und URL ausfüllen.");
      return;
    }
    if (!validateLabelOrToast(newLabel)) return;

    try {
      await createSite.mutateAsync({
        name: newName.trim(),
        topic: newTopic.trim(),
        url: newUrl.trim(),
        label: newLabel.trim(),
      } as Omit<MedtechSite, "id">);
      toast.success("Seite gespeichert.");
      setIsModalOpen(false);
      resetNewForm();
    } catch (e: any) {
      toast.error(e?.message ?? "Speichern fehlgeschlagen");
    }
  }

  // Edit mode + drafts
  const [editMode, setEditMode] = useState(false);
  type Draft = { name: string; topic: string; url: string; label: string };
  const [drafts, setDrafts] = useState<Record<number, Draft>>({});

  function toggleEditMode() {
    if (!editMode) {
      const map: Record<number, Draft> = {};
      sites.forEach((s) => {
        map[s.id] = {
          name: s.name,
          topic: s.topic,
          url: s.url,
          label: s.label,
        };
      });
      setDrafts(map);
    } else {
      setDrafts({});
    }
    setEditMode((v) => !v);
  }
  function updateDraft(id: number, field: keyof Draft, value: string) {
    setDrafts((d) => ({ ...d, [id]: { ...d[id], [field]: value } }));
  }
  async function saveRow(id: number) {
    const d = drafts[id];
    if (!d) return;
    if (!validateLabelOrToast(d.label)) return;
    try {
      await updateSite.mutateAsync({ id, patch: d });
      toast.success("Änderungen gespeichert.");
    } catch (e: any) {
      toast.error(e?.message ?? "Speichern fehlgeschlagen");
    }
  }
  function resetRow(id: number) {
    const src = sites.find((s) => s.id === id);
    if (!src) return;
    setDrafts((d) => ({
      ...d,
      [id]: {
        name: src.name,
        topic: src.topic,
        url: src.url,
        label: src.label,
      },
    }));
  }

  // Delete
  const [deletingId, setDeletingId] = useState<number | null>(null);
  async function handleDelete(id: number) {
    try {
      setDeletingId(id);
      await deleteSite.mutateAsync(id);
      toast.success("Seite gelöscht.");
    } catch (e: any) {
      toast.error(e?.message ?? "Löschen fehlgeschlagen");
    } finally {
      setDeletingId(null);
    }
  }

  // 🔧 Compare modal state
  const [compareOpen, setCompareOpen] = useState(false);
  const [compareLabel, setCompareLabel] = useState<string | undefined>(
    undefined
  );

  // Configurator modal (from "Jetzt scrappen")
  const [cfgOpen, setCfgOpen] = useState(false);
  const [cfgLabel, setCfgLabel] = useState("");
  const [cfgUrl, setCfgUrl] = useState("");
  const [cfgProject, setCfgProject] = useState<string | undefined>(undefined);
  const [cfgDefaultJob, setCfgDefaultJob] = useState("");
  async function openConfigurator(row: MedtechSite) {
    setCfgLabel(row.label);
    setCfgUrl(row.url);
    setCfgProject(row.topic || undefined);
    setCfgDefaultJob(`MedTech: ${row.name}`);
    setCfgOpen(true);
  }

  // "Vergangene Diffs" scroll helper
  const historyRef = useRef<HTMLDivElement | null>(null);
  const scrollTo = (ref: React.RefObject<HTMLElement>) =>
    setTimeout(
      () =>
        ref.current?.scrollIntoView({
          behavior: "smooth",
          block: "start",
          inline: "nearest",
        }),
      40
    );

  const [historyLabelFilter, setHistoryLabelFilter] = useState<string | null>(
    null
  );
  function goToPastDiffs(label: string) {
    setHistoryLabelFilter(label);
    scrollTo(historyRef);
  }

  /* ---------------- Diff selection + run mutation ---------------- */

  const [diffType, setDiffType] = useState<"html" | "text">("html");

  const [selectedLabel, setSelectedLabel] = useState<string | undefined>();
  const [oldId, setOldId] = useState<number | undefined>();
  const [newId, setNewId] = useState<number | undefined>();

  // Fetch snapshots for the currently selected label (drives VersionSelector)
  const {
    data: scrapes,
    isLoading: scrapesLoading,
    isError: scrapesError,
  } = useScrapesByLabel(selectedLabel ?? "");

  const { mutateAsync: compareHtml, isPending: diffLoading } =
    useHtmlDiffMutation();

  const [diffResult, setDiffResult] = useState<any>(null);
  const [aiReport, setAiReport] = useState("");
  const [rawDiffs, setRawDiffs] = useState<any>(null);
  const [selectedHistory, setSelectedHistory] = useState<any>(null);
  const [diffTab, setDiffTab] = useState<"diff" | "screenshots">("diff");

  const leftShotRef = useRef<HTMLDivElement | null>(null);
  const rightShotRef = useRef<HTMLDivElement | null>(null);
  const syncingScroll = useRef(false);
  const aiReportRef = useRef<HTMLDivElement | null>(null);
  const diffResultAnchorRef = useRef<HTMLDivElement | null>(null);

  const syncScroll = (origin: "left" | "right") => {
    if (syncingScroll.current) return;
    const left = leftShotRef.current;
    const right = rightShotRef.current;
    if (!left || !right) return;
    const src = origin === "left" ? left : right;
    const dest = origin === "left" ? right : left;
    const max = src.scrollHeight - src.clientHeight;
    if (max <= 0) return;
    const ratio = src.scrollTop / max;
    const destMax = dest.scrollHeight - dest.clientHeight;
    syncingScroll.current = true;
    dest.scrollTop = ratio * destMax;
    requestAnimationFrame(() => {
      syncingScroll.current = false;
    });
  };

  if (labelsError) toast.error("Fehler beim Laden der Seiten/Labels.");
  if (scrapesError) toast.error("Fehler beim Laden der Snapshots.");

  const handleCompare = async () => {
    if (!oldId || !newId) return;
    const res = await compareHtml({
      old_id: Number(oldId),
      new_id: Number(newId),
      diff_type: diffType,
    });
    setDiffResult(res);
    setAiReport("");
    setSelectedHistory(null);
    setRawDiffs(null);

    // Kick global watcher
    queryClient.invalidateQueries({ queryKey: ["diff-history-global"] });

    setTimeout(
      () => diffResultAnchorRef.current?.scrollIntoView({ behavior: "smooth" }),
      100
    );
  };

  const { data: history, refetch: refetchHistory } = useDiffHistory();

  // Current history entry for selected pair
  const currentEntry = useMemo(() => {
    if (!history || !oldId || !newId) return null;
    return (
      history.find(
        (h: any) => h.old_id === Number(oldId) && h.new_id === Number(newId)
      ) || null
    );
  }, [history, oldId, newId]);

  const aiReady = !!currentEntry?.final_report;
  const aiLoading = !aiReady && !!diffResult;

  const handleAiSummary = () => {
    const entry = selectedHistory ?? currentEntry;
    if (entry?.final_report) {
      setAiReport(entry.final_report);
      setRawDiffs(parseMaybeJson(entry.raw_diffs || null));
      setTimeout(() => {
        aiReportRef.current?.scrollIntoView({ behavior: "smooth" });
      }, 100);
    }
  };

  // Global watcher for pending -> ready summaries
  const keyFor = (h: any) => `${h.old_id}:${h.new_id}`;
  const readySeenRef = useRef<Set<string>>(new Set());
  const pendingRef = useRef<Set<string>>(new Set());
  const seededRef = useRef(false);

  useQuery({
    queryKey: ["diff-history-global"],
    queryFn: async () => {
      const res = await refetchHistory();
      return res.data ?? [];
    },
    enabled: true,
    refetchInterval: (items: any) => {
      const list = (items as any[]) ?? [];
      const hasPending = list.some((h) => !h.final_report);
      return hasPending ? 4000 : false;
    },
    refetchIntervalInBackground: true,
    refetchOnWindowFocus: false,
    onSuccess: (list: any[]) => {
      const items = list || [];
      if (!seededRef.current) {
        for (const h of items) {
          const k = keyFor(h);
          if (h.final_report) {
            readySeenRef.current.add(k);
          } else {
            pendingRef.current.add(k);
          }
        }
        seededRef.current = true;
        return;
      }
      for (const h of items) {
        const k = keyFor(h);
        if (h.final_report) {
          if (pendingRef.current.has(k) && !readySeenRef.current.has(k)) {
            readySeenRef.current.add(k);
            pendingRef.current.delete(k);
            toast.success(
              `KI-Zusammenfassung bereit: ${h.old_id} → ${h.new_id}` as string,
              {
                action: {
                  label: "Öffnen",
                  onClick: () => {
                    if (!h.report) {
                      toast.error("Dieser Eintrag enthält keinen HTML-Diff.");
                      return;
                    }
                    setDiffResult(h.report);
                    setAiReport(h.final_report || "");
                    setRawDiffs(parseMaybeJson(h.raw_diffs || null));
                    setSelectedHistory(h);
                    setOldId(h.old_id);
                    setNewId(h.new_id);
                    setTimeout(() => {
                      aiReportRef.current?.scrollIntoView({
                        behavior: "smooth",
                      });
                    }, 100);
                  },
                },
              }
            );
          } else {
            readySeenRef.current.add(k);
            pendingRef.current.delete(k);
          }
        } else {
          if (!readySeenRef.current.has(k)) {
            pendingRef.current.add(k);
          }
        }
      }
    },
  });

  const rawDiffsMarkdown = diffsToMarkdown(rawDiffs);

  /* ---------------- FDA Warning Letters ---------------- */
  const { data: rows, loading, error, fetchLetters } = useFDAWarningLetters();

  /* ---------------- Handlers to open Compare ---------------- */
  async function openCompare(label: string) {
    setSelectedLabel(label);
    setOldId(undefined);
    setNewId(undefined);
    setCompareLabel(label);
    setCompareOpen(true);

    await queryClient.refetchQueries({
      queryKey: ["htmlScrapes", "byLabel", label],
    });
  }

  /* ---------------------------------------------------------------------- */
  return (
    <main className="min-h-screen bg-gray-50 p-8 space-y-12">
      <h1 className="text-4xl font-extrabold text-teal-700">
        Medizintechnik-Übersicht
      </h1>

      {/* ================================================================
          1) DB Sites Table (Label REQUIRED; kebab-case)
          ================================================================ */}
      <section className="space-y-3">
        <header className="flex items-center justify-between">
          <h2 className="text-xl font-semibold">MedTech-Webseiten (DB)</h2>
          <div className="flex items-center gap-3">
            {isError ? (
              <span className="text-xs rounded px-2 py-1 bg-red-100 text-red-700">
                Fehler beim Laden
              </span>
            ) : (
              <span className="text-xs rounded px-2 py-1 bg-green-100 text-green-700">
                DB-Modus
              </span>
            )}
            <Button
              variant="outline"
              onClick={toggleEditMode}
              className="flex items-center gap-2"
            >
              {editMode ? (
                <>
                  <Check className="h-4 w-4" /> Fertig
                </>
              ) : (
                <>
                  <Pencil className="h-4 w-4" /> Bearbeiten
                </>
              )}
            </Button>
            <Button
              className="bg-teal-600 text-white"
              onClick={() => setIsModalOpen(true)}
            >
              <Plus className="mr-2 h-4 w-4" /> Neue Seite
            </Button>
          </div>
        </header>

        <div className="overflow-x-auto rounded-xl border">
          <table className="w-full min-w-[1200px] text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th
                  className="px-3 py-2 text-left font-medium cursor-pointer select-none w-48 whitespace-nowrap"
                  onClick={() => toggleSort("topic")}
                  title="nach Thema sortieren"
                >
                  Thema{" "}
                  {sortBy === "topic" ? (sortDir === "asc" ? "↑" : "↓") : ""}
                </th>
                <th
                  className="px-3 py-2 text-left font-medium cursor-pointer select-none w-64 whitespace-nowrap"
                  onClick={() => toggleSort("name")}
                  title="nach Name sortieren"
                >
                  Name{" "}
                  {sortBy === "name" ? (sortDir === "asc" ? "↑" : "↓") : ""}
                </th>
                <th
                  className="px-3 py-2 text-left font-medium cursor-pointer select-none w-[540px] whitespace-nowrap"
                  onClick={() => toggleSort("url")}
                  title="nach URL sortieren"
                >
                  URL {sortBy === "url" ? (sortDir === "asc" ? "↑" : "↓") : ""}
                </th>
                <th
                  className="px-3 py-2 text-left font-medium cursor-pointer select-none w-56 whitespace-nowrap"
                  onClick={() => toggleSort("label")}
                  title="nach Label sortieren"
                >
                  Label{" "}
                  {sortBy === "label" ? (sortDir === "asc" ? "↑" : "↓") : ""}
                </th>
                <th className="px-3 py-2 text-right font-medium w-[420px] whitespace-nowrap">
                  Aktionen
                </th>
              </tr>

              {/* Filter-Zeile */}
              <tr className="bg-white">
                <th className="px-3 py-2">
                  <div className="relative">
                    <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      placeholder="Filter Thema…"
                      value={filters.topic}
                      onChange={(e) => setFilter("topic", e.target.value)}
                      className="h-9 pl-8 pr-2 rounded-lg border-gray-300 placeholder:text-gray-400 focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:border-teal-500"
                    />
                  </div>
                </th>
                <th className="px-3 py-2">
                  <div className="relative">
                    <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      placeholder="Filter Name…"
                      value={filters.name}
                      onChange={(e) => setFilter("name", e.target.value)}
                      className="h-9 pl-8 pr-2 rounded-lg border-gray-300 placeholder:text-gray-400 focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:border-teal-500"
                    />
                  </div>
                </th>
                <th className="px-3 py-2">
                  <div className="relative">
                    <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      placeholder="Filter URL…"
                      value={filters.url}
                      onChange={(e) => setFilter("url", e.target.value)}
                      className="h-9 pl-8 pr-2 rounded-lg border-gray-300 placeholder:text-gray-400 focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:border-teal-500"
                    />
                  </div>
                </th>
                <th className="px-3 py-2">
                  <div className="relative">
                    <Search className="absolute left-2 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
                    <Input
                      placeholder="Filter Label…"
                      value={filters.label}
                      onChange={(e) => setFilter("label", e.target.value)}
                      className="h-9 pl-8 pr-2 rounded-lg border-gray-300 placeholder:text-gray-400 focus-visible:ring-2 focus-visible:ring-teal-500 focus-visible:border-teal-500"
                    />
                  </div>
                </th>
                <th className="px-3 py-2"></th>
              </tr>
            </thead>

            <tbody>
              {isLoading ? (
                <tr>
                  <td
                    className="px-3 py-6 text-center text-gray-500"
                    colSpan={5}
                  >
                    Lade…
                  </td>
                </tr>
              ) : visibleRows.length === 0 ? (
                <tr>
                  <td
                    className="px-3 py-6 text-center text-gray-500"
                    colSpan={5}
                  >
                    Keine Einträge
                  </td>
                </tr>
              ) : (
                visibleRows.map((r) => {
                  const d = drafts[r.id];

                  // Previously we only enabled Compare if the label existed in useLabels()
                  // Now we ALSO enable it if the label was just configured for scraping (UI-level).
                  const existsInDiff =
                    !labelsLoading &&
                    !labelsError &&
                    labelsList.includes(r.label);
                  const uiEnabled = justEnabledLabels.has(r.label);
                  const canCompare = existsInDiff || uiEnabled;

                  return (
                    <tr key={r.id} className="border-t">
                      <td className="px-3 py-2">
                        {editMode ? (
                          <Input
                            className="h-8"
                            value={d?.topic ?? ""}
                            onChange={(e) =>
                              updateDraft(r.id, "topic", e.target.value)
                            }
                          />
                        ) : (
                          r.topic
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editMode ? (
                          <Input
                            className="h-8"
                            value={d?.name ?? ""}
                            onChange={(e) =>
                              updateDraft(r.id, "name", e.target.value)
                            }
                          />
                        ) : (
                          r.name
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editMode ? (
                          <Input
                            className="h-8 w-[540px] max-w-full"
                            value={d?.url ?? ""}
                            onChange={(e) =>
                              updateDraft(r.id, "url", e.target.value)
                            }
                          />
                        ) : (
                          <div className="max-w-[540px]">
                            <a
                              href={r.url}
                              target="_blank"
                              rel="noreferrer"
                              className="underline block truncate"
                              title={r.url}
                            >
                              {r.url}
                            </a>
                          </div>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        {editMode ? (
                          <Input
                            className="h-8"
                            value={d?.label ?? ""}
                            onChange={(e) =>
                              updateDraft(r.id, "label", e.target.value)
                            }
                            placeholder="kebab-case (z. B. medtronic-ifu)"
                          />
                        ) : (
                          <code className="px-2 py-1 bg-gray-100 rounded">
                            {r.label}
                          </code>
                        )}
                      </td>
                      <td className="px-3 py-2">
                        <div className="flex justify-end gap-2">
                          {editMode ? (
                            <>
                              <Button
                                variant="ghost"
                                onClick={() => saveRow(r.id)}
                                title="Speichern"
                              >
                                <Check className="h-4 w-4" />
                              </Button>
                              <Button
                                variant="ghost"
                                onClick={() => resetRow(r.id)}
                                title="Zurücksetzen"
                              >
                                <X className="h-4 w-4" />
                              </Button>
                            </>
                          ) : (
                            <>
                              {/* Configure / Jetzt scrappen */}
                              <Button
                                variant="secondary"
                                className="text-teal-700"
                                onClick={() => openConfigurator(r)}
                                title="Scraper konfigurieren"
                              >
                                <Play className="h-4 w-4 mr-1" /> Scrappen
                              </Button>

                              {/* Past diffs */}
                              <Button
                                variant="outline"
                                onClick={() => goToPastDiffs(r.label)}
                                title="Vergangene Diffs anzeigen"
                                className="flex items-center gap-1"
                              >
                                <History className="h-4 w-4" />
                                Diffs
                              </Button>

                              {/* Compare Versions — now always rendered; disabled until available */}
                              <Button
                                variant="outline"
                                onClick={() => openCompare(r.label)}
                                title="Compare Versions"
                                disabled={!canCompare}
                                className="flex items-center gap-1"
                              >
                                <GitCompare className="h-4 w-4" />
                                Versions
                              </Button>

                              {/* Delete */}
                              <AlertDialog>
                                <AlertDialogTrigger asChild>
                                  <button
                                    type="button"
                                    title="Löschen"
                                    className="inline-grid place-items-center w-9 h-9 rounded-lg text-red-600 hover:text-red-700 hover:bg-red-50 ring-1 ring-transparent"
                                  >
                                    <Trash2 className="h-4 w-4" />
                                  </button>
                                </AlertDialogTrigger>
                                <AlertDialogContent>
                                  <AlertDialogHeader>
                                    <AlertDialogTitle>
                                      Eintrag löschen?
                                    </AlertDialogTitle>
                                    <AlertDialogDescription>
                                      Diese Aktion kann nicht rückgängig gemacht
                                      werden.
                                    </AlertDialogDescription>
                                  </AlertDialogHeader>
                                  <AlertDialogFooter>
                                    <AlertDialogCancel>
                                      Abbrechen
                                    </AlertDialogCancel>
                                    <AlertDialogAction
                                      onClick={() => handleDelete(r.id)}
                                      className="bg-red-600 text-white hover:bg-red-700"
                                    >
                                      Löschen
                                    </AlertDialogAction>
                                  </AlertDialogFooter>
                                </AlertDialogContent>
                              </AlertDialog>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>

        {/* Add Modal */}
        <Dialog open={isModalOpen} onOpenChange={setIsModalOpen}>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Neue MedTech-Website hinzufügen</DialogTitle>
              <DialogDescription>
                Name, Themenbereich, URL und <strong>Label</strong> sind
                erforderlich.
              </DialogDescription>
            </DialogHeader>
            <div className="space-y-3">
              <Input
                placeholder="Name"
                value={newName}
                onChange={(e) => setNewName(e.target.value)}
              />
              <Input
                placeholder="Themenbereich"
                value={newTopic}
                onChange={(e) => setNewTopic(e.target.value)}
              />
              <Input
                placeholder="URL"
                value={newUrl}
                onChange={(e) => setNewUrl(e.target.value)}
              />
              <div className="space-y-1">
                <Input
                  placeholder="Label (kebab-case, z. B. medtronic-ifu)"
                  value={newLabel}
                  onChange={(e) => setNewLabel(e.target.value)}
                />
                <p className="text-xs text-amber-700 bg-amber-50 border border-amber-200 rounded px-2 py-1">
                  <strong>Wichtig:</strong> Das Label verknüpft alle künftigen
                  Scrapes und dient als Filter im Diff-Viewer &amp; in
                  „Vergangene Diffs“.
                </p>
              </div>

              <Button
                className="bg-teal-600 text-white w-full"
                onClick={handleAdd}
                disabled={createSite.isPending}
              >
                {createSite.isPending ? "Speichern…" : "Speichern"}
              </Button>
            </div>
          </DialogContent>
        </Dialog>

        {/* Configurator Modal */}
        <ConfiguratorModal
          open={cfgOpen}
          onOpenChange={setCfgOpen}
          label={cfgLabel}
          url={cfgUrl}
          project={cfgProject}
          defaultJobName={cfgDefaultJob}
          onCreated={async (lbl) => {
            // keep labels fresh + warm the scrapes key

            await queryClient.refetchQueries({
              queryKey: ["htmlScrapes", "byLabel", lbl],
            });

            // ⏱️ enable Compare after 5 seconds + toast
            if (enableTimerRef.current) clearTimeout(enableTimerRef.current);
            enableTimerRef.current = window.setTimeout(() => {
              setJustEnabledLabels((prev) => new Set(prev).add(lbl));
              toast.success(`Compare Versions aktiviert`, {
                description: `Label "${lbl}" ist jetzt bereit zum Vergleichen.`,
              });
            }, 5000);

            // (Optional) do NOT auto-open the compare modal anymore
            // openCompare(lbl);  // <- remove/leave commented if you only want the button to enable
          }}
        />

        {/* Compare Modal (NEW) */}
        <CompareModal
          open={compareOpen}
          onOpenChange={setCompareOpen}
          label={compareLabel}
          diffType={diffType}
          setDiffType={setDiffType}
          scrapes={scrapes}
          scrapesLoading={scrapesLoading}
          scrapesError={!!scrapesError}
          oldId={oldId}
          setOldId={setOldId}
          newId={newId}
          setNewId={setNewId}
          onCompare={handleCompare}
        />
      </section>

      {/* Anchor for diff results scroll */}
      <div ref={diffResultAnchorRef} />

      {/* ================================================================
          2) Diff Results + AI Analysis (unchanged, still on page)
          ================================================================ */}
      {diffResult && (
        <section className="bg-white rounded-lg shadow p-6 space-y-4">
          <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
            <h2 className="text-xl font-semibold">Diff Ergebnisse</h2>
            <div className="flex flex-wrap gap-2">
              <Button
                variant="outline"
                onClick={() => {
                  setDiffResult(null);
                  setAiReport("");
                  setSelectedHistory(null);
                  setRawDiffs(null);
                }}
                className="min-w-[120px] flex items-center justify-center gap-1"
              >
                <X className="w-4 h-4" /> Schließen
              </Button>
              <Button
                onClick={handleAiSummary}
                disabled={!aiReady}
                aria-busy={aiLoading}
                className="min-w-[150px] flex items-center justify-center gap-2"
              >
                {aiLoading ? (
                  <Loader2 className="animate-spin w-4 h-4" />
                ) : (
                  <Sparkles className="w-4 h-4" />
                )}
                Analyse anzeigen
              </Button>
            </div>
          </div>

          <div className="flex gap-2 mb-4">
            <Button
              variant={diffTab === "diff" ? "default" : "outline"}
              onClick={() => setDiffTab("diff")}
            >
              HTML Diff
            </Button>
            <Button
              variant={diffTab === "screenshots" ? "default" : "outline"}
              onClick={() => setDiffTab("screenshots")}
            >
              Screenshots
            </Button>
          </div>

          {diffTab === "diff" ? (
            <DiffDisplay diffJson={diffResult} />
          ) : (
            <div className="flex flex-col items-center gap-6">
              {diffResult.oldScreenshot && diffResult.newScreenshot ? (
                <>
                  <div className="flex flex-col md:flex-row gap-6 w-full">
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-2 text-xs uppercase tracking-wide text-gray-600">
                        <span>Alt</span>
                        <span className="font-mono text-[10px] text-gray-400 break-all max-w-[60%]">
                          {diffResult.oldScreenshot}
                        </span>
                      </div>
                      <div
                        ref={leftShotRef}
                        onScroll={() => syncScroll("left")}
                        className="relative border rounded-lg bg-white shadow-sm max-h-[78vh] overflow-auto group"
                      >
                        <img
                          crossOrigin="anonymous"
                          src={resolveScreenshotSrc(diffResult.oldScreenshot)}
                          alt="Old Screenshot"
                          className="w-full h-auto select-none"
                          loading="lazy"
                          onError={(e) => {
                            (
                              e.currentTarget as HTMLImageElement
                            ).style.opacity = "0.4";
                            (e.currentTarget as HTMLImageElement).alt =
                              "Old Screenshot nicht ladbar";
                          }}
                        />
                      </div>
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between mb-2 text-xs uppercase tracking-wide text-gray-600">
                        <span>Neu</span>
                        <span className="font-mono text-[10px] text-gray-400 break-all max-w-[60%]">
                          {diffResult.newScreenshot}
                        </span>
                      </div>
                      <div
                        ref={rightShotRef}
                        onScroll={() => syncScroll("right")}
                        className="relative border rounded-lg bg-white shadow-sm max-h-[78vh] overflow-auto group"
                      >
                        <img
                          crossOrigin="anonymous"
                          src={resolveScreenshotSrc(diffResult.newScreenshot)}
                          alt="New Screenshot"
                          className="w-full h-auto select-none"
                          loading="lazy"
                          onError={(e) => {
                            (
                              e.currentTarget as HTMLImageElement
                            ).style.opacity = "0.4";
                            (e.currentTarget as HTMLImageElement).alt =
                              "Neuer Screenshot nicht ladbar";
                          }}
                        />
                      </div>
                    </div>
                  </div>
                  <div className="w-full flex items-center justify-end gap-4 mt-2 text-[10px] text-gray-500">
                    <span>Synchrones Scrollen aktiv</span>
                  </div>
                </>
              ) : (
                <div className="text-center text-sm text-gray-600 bg-gray-50 border border-dashed border-gray-300 rounded-lg p-6 w-full">
                  <p className="mb-2 font-medium">
                    Keine Screenshots verfügbar
                  </p>
                  <p className="text-xs text-gray-500 max-w-md mx-auto">
                    Für dieses Diff wurden keine Screenshot-Dateinamen
                    zurückgegeben.
                  </p>
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {aiReport && (
        <section
          ref={aiReportRef}
          className="bg-white rounded-2xl shadow-lg border p-6 space-y-6"
        >
          <div className="flex items-center justify-between bg-gradient-to-r from-[#097464] to-[#2cc4ad] px-6 py-4 rounded-lg">
            <div className="flex items-center gap-3">
              <div className="w-8 h-8 bg-white/20 rounded-full flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-white" />
              </div>
              <h2 className="text-xl font-bold text-white">Änderungsanalyse</h2>
            </div>
          </div>
          <div className="space-y-4">
            <h3 className="text-xl font-bold text[#29BBA4] flex items-center gap-2">
              <Sparkles className="w-5 h-5 text-[#29BBA4]" /> KI-generierte
              Zusammenfassung
            </h3>
            <div className="bg-gray-50 p-5 rounded-lg border">
              <div className="max-w-none">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={markdownComponents}
                >
                  {aiReport}
                </ReactMarkdown>
              </div>
            </div>
          </div>
          <div className="space-y-4">
            <h3 className="text-xl font-bold text[#29BBA4] flex items-center gap-2">
              <Code className="w-5 h-5 text-[#29BBA4]" /> Detaillierte
              inhaltliche Änderungen
            </h3>
            <div className="bg-gray-50 p-5 rounded-lg border">
              <div className="max-w-none">
                <ReactMarkdown
                  remarkPlugins={[remarkGfm]}
                  components={markdownComponents}
                >
                  {rawDiffsMarkdown}
                </ReactMarkdown>
              </div>
            </div>
          </div>
          <div className="flex justify-end pt-4">
            <Button
              onClick={() => {
                setAiReport("");
                setSelectedHistory(null);
                setRawDiffs(null);
              }}
              className="bg-[#29BBA4] hover:bg-[#3AAE9C] text-white"
            >
              Schließen
            </Button>
          </div>
        </section>
      )}

      {/* ================================================================
          3) Past Diffs (table view, better organization)
          ================================================================ */}
      <section
        ref={historyRef}
        className="bg-white rounded-lg shadow p-6 space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-xl font-semibold">Vergangene Diffs</h2>
          <div className="flex items-center gap-2">
            <Select
              value={historyLabelFilter ?? "ALL"}
              onValueChange={(v) =>
                setHistoryLabelFilter(v === "ALL" ? null : v)
              }
            >
              <SelectTrigger className="w-[220px]">
                <SelectValue placeholder="Label filtern" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="ALL">Alle Labels</SelectItem>
                {Array.from(
                  new Set(
                    (history ?? []).map((h: any) => h.label).filter(Boolean)
                  )
                ).map((lbl) => (
                  <SelectItem key={lbl as string} value={lbl as string}>
                    {lbl as string}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            {historyLabelFilter && (
              <Button
                variant="outline"
                onClick={() => setHistoryLabelFilter(null)}
              >
                Filter entfernen
              </Button>
            )}
          </div>
        </div>

        <div className="overflow-x-auto rounded-lg border">
          <table className="w-full text-sm">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-3 py-2 text-left w-56">Label</th>
                <th className="px-3 py-2 text-left w-28">Old ID</th>
                <th className="px-3 py-2 text-left w-28">New ID</th>
                <th className="px-3 py-2 text-left w-56">Zeitpunkt</th>
                <th className="px-3 py-2 text-right w-28">Aktion</th>
              </tr>
            </thead>
            <tbody>
              {(historyLabelFilter
                ? (history || []).filter(
                    (h: any) => h.label === historyLabelFilter
                  )
                : history || []
              )
                ?.slice()
                .sort(
                  (a: any, b: any) =>
                    new Date(b.timestamp).getTime() -
                    new Date(a.timestamp).getTime()
                )
                .map((h: any) => (
                  <tr key={h.id} className="border-t">
                    <td className="px-3 py-2">
                      <span className="text-teal-700">{h.label ?? "—"}</span>
                    </td>
                    <td className="px-3 py-2 tabular-nums">{h.old_id}</td>
                    <td className="px-3 py-2 tabular-nums">{h.new_id}</td>
                    <td className="px-3 py-2">
                      {format(
                        toZonedTime(h.timestamp, "Europe/Berlin"),
                        "dd.MM.yyyy, HH:mm"
                      )}
                    </td>
                    <td className="px-3 py-2">
                      <div className="flex justify-end">
                        <Button
                          variant="ghost"
                          className="flex items-center gap-2"
                          onClick={() => {
                            if (!h.report) {
                              toast.error(
                                "Dieser Eintrag enthält keinen HTML-Diff."
                              );
                              return;
                            }
                            setDiffResult(h.report);
                            setAiReport(h.final_report || "");
                            setRawDiffs(parseMaybeJson(h.raw_diffs || null));
                            setSelectedHistory(h);
                            setOldId(h.old_id);
                            setNewId(h.new_id);
                            setTimeout(() => {
                              diffResultAnchorRef.current?.scrollIntoView({
                                behavior: "smooth",
                              });
                            }, 60);
                          }}
                        >
                          <Code className="w-4 h-4" /> Öffnen
                        </Button>
                      </div>
                    </td>
                  </tr>
                ))}

              {(!history ||
                (historyLabelFilter
                  ? (history || []).filter(
                      (h: any) => h.label === historyLabelFilter
                    )
                  : history || []
                ).length === 0) && (
                <tr>
                  <td
                    className="px-3 py-6 text-center text-gray-600"
                    colSpan={5}
                  >
                    Noch keine Diffs.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>

      {/* ================================================================
          4) FDA Warning Letters
          ================================================================ */}
      <section className="bg-white rounded-2xl shadow-lg p-6">
        <h2 className="text-2xl font-semibold mb-4">
          FDA Warning Letter Scraper
        </h2>
        <FDAWarningLetterForm onSubmit={fetchLetters} loading={loading} />
        {error && <p className="text-red-600 mb-4">{error}</p>}
        <WarningLettersTable rows={rows} />
      </section>

      <section className="bg-white rounded-2xl shadow-lg p-6">
        <h2 className="text-2xl font-semibold mb-2">Warning Letters</h2>
        <p className="mb-4">
          Alle Warning Letters findet man hier:&nbsp;
          <a
            href="https://www.fda.gov/inspections-compliance-enforcement-and-criminal-investigations/compliance-actions-and-activities/warning-letters"
            target="_blank"
            rel="noreferrer"
            className="text-teal-600 hover:underline"
          >
            FDA Warning Letters
          </a>
        </p>
      </section>
    </main>
  );
}

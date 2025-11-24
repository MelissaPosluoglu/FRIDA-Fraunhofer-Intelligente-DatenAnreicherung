import { useEffect, useState } from "react";
import { fetchAiSummary } from "@/services/diff/diffVersionsService";

interface DiffViewerProps {
  url: string;   // URL of the page being compared
  oldId: string; // ID of the older scrape version
  newId: string; // ID of the newer scrape version
}

interface DiffChunk {
  id: string;       // Chunk identifier
  htmlDiff: string; // HTML-formatted diff for this chunk
}

interface Comparison {
  summaryHtml: string;    // General summary of differences
  chunks: DiffChunk[];    // List of detailed difference chunks
  oldScreenshot?: string; // Optional screenshot (before)
  newScreenshot?: string; // Optional screenshot (after)
}

interface DiffViewerProps {
  url: string;   // URL of the page being compared
  oldId: string; // ID of the older scrape version
  newId: string; // ID of the newer scrape version
}

interface DiffChunk {
  id: string;       // Chunk identifier
  htmlDiff: string; // HTML-formatted diff for this chunk
}

interface Comparison {
  summaryHtml: string;    // General summary of differences
  chunks: DiffChunk[];    // List of detailed difference chunks
  oldScreenshot?: string; // Optional screenshot (before)
  newScreenshot?: string; // Optional screenshot (after)
}

// ─── DIFF VIEWER COMPONENT ──────────────────────────────────────────────────────
export default function DiffViewer({ url, oldId, newId }: DiffViewerProps) {
  const [comp, setComp] = useState<Comparison | null>(null);
  const [openChunk, setOpenChunk] = useState<string | null>(null);

  // AI-generated summary state
  const [aiSummary, setAiSummary] = useState<string>("");
  const [loadingSummary, setLoadingSummary] = useState(false);

  const BASE_URL = import.meta.env.VITE_API_URL;

  useEffect(() => {
    // 1) Load comparison data (summary + chunks)
    fetch(
      `${BASE_URL}/api/medtech/diff?url=${encodeURIComponent(
        url
      )}&oldId=${oldId}&newId=${newId}`
    )
      .then((r) => r.json())
      .then((data: Comparison) => setComp(data))
      .catch(console.error);

    // 2) Start AI summary generation in the background immediately
    setLoadingSummary(true);
    fetchAiSummary(oldId, newId)
      .then((s) => setAiSummary(s))
      .catch(console.error)
      .finally(() => setLoadingSummary(false));
  }, [url, oldId, newId, BASE_URL]);

  if (!comp) return <p>Lädt Vergleich…</p>;

  return (
    <div>
      {/* Default (non-AI) summary */}
      <section className="bg-white rounded-lg shadow p-6 mb-6">
        <h2 className="text-xl font-semibold mb-2">Zusammenfassung</h2>
        <div
          className="prose max-w-none"
          dangerouslySetInnerHTML={{ __html: comp.summaryHtml }}
        />
      </section>

      {/* AI-generated summary */}
      <section className="bg-white rounded-lg shadow p-6 mb-6">
        <div className="flex justify-between items-center mb-2">
          <h2 className="text-xl font-semibold">KI-Summary</h2>
          <button
            onClick={async () => {
              setLoadingSummary(true);
              const s = await fetchAiSummary(oldId, newId);
              setAiSummary(s);
              setLoadingSummary(false);
            }}
            className="px-3 py-1.5 bg-teal-600 text-white rounded hover:bg-teal-700"
          >
            KI-Summary neu erstellen
          </button>
        </div>

        {loadingSummary && <p>KI-Summary wird erstellt…</p>}
        {!loadingSummary && aiSummary && (
          <div
            className="prose max-w-none text-gray-800"
            dangerouslySetInnerHTML={{ __html: aiSummary }}
          />
        )}
      </section>

      {/* Detailed differences (expandable chunks) */}
      <section>
        <h3 className="text-lg font-semibold mb-4">Detail-Unterschiede</h3>
        <ul>
          {comp.chunks.map((chunk: DiffChunk) => (
            <li key={chunk.id} className="mb-4">
              {/* Toggle button for showing/hiding chunk */}              
              <button
                onClick={() =>
                  setOpenChunk(openChunk === chunk.id ? null : chunk.id)
                }
                className="text-teal-600 hover:underline"
              >
                {openChunk === chunk.id ? "▼" : "▶"} Chunk {chunk.id}
              </button>
              {/* Render diff content if this chunk is open */}              
              {openChunk === chunk.id && (
                <div
                  className="mt-2 border rounded p-4 bg-gray-50 overflow-auto"
                  dangerouslySetInnerHTML={{ __html: chunk.htmlDiff }}
                />
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

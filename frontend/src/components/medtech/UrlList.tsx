// frontend/src/components/medtech/UrlList.tsx
import { useEffect, useState } from 'react';

export interface UrlEntry {
  url: string;
  last_scrape: string;       // ISO timestamp of the latest scrape (not strictly used below)
  runs: { id: string; timestamp: string }[]; // individual scrape runs for this URL
}

export interface UrlListProps {
  // Callback fired once both an "old" and a "new" run have been chosen for the same URL.
  onSelect: (url: string, oldId: string, newId: string) => void;
}

export default function UrlList({ onSelect }: UrlListProps) {
  // List of URLs and their scrape runs fetched from the backend.
  const [entries, setEntries] = useState<UrlEntry[]>([]);
  // Current selection: the URL row we’re working on and the chosen old/new run IDs.
  const [sel, setSel] = useState({ url: '', oldId: '', newId: '' });

  useEffect(() => {
    // Fetch the available URLs and their runs on mount.
    // NOTE: This assumes the endpoint returns JSON compatible with UrlEntry[].
    fetch('/api/medtech/urls')
      .then(r => r.json())
      .then(setEntries)
      .catch(console.error);
  }, []);

  /**
   * Update the selection for a given URL and slot ('oldId' or 'newId').
   * If both old and new are filled afterwards, emit the onSelect callback.
   */

  const pick = (url: string, id: string, slot: 'oldId'|'newId') => {
    setSel(s => {
      const next = { ...s, url, [slot]: id };
      if (next.oldId && next.newId) onSelect(next.url, next.oldId, next.newId);
      return next;
    });
  };

  return (
    <div>
       {/* Heading */}
      <h2 className="text-xl font-bold mb-4">Verfügbare URLs</h2>
      
       {/* Table listing URLs and selectable runs */}
      <table className="w-full table-auto mb-6">
        <thead><tr className="bg-gray-100">
          <th className="p-2">URL</th>
          <th className="p-2">Last Scrape</th>
          <th className="p-2">Old</th>
          <th className="p-2">New</th>
        </tr></thead>
        <tbody>
          {entries.map(e => {
            // Sort runs descending by timestamp so the newest appears first in the dropdowns
            const runs = [...e.runs].sort(
              (a,b)=>new Date(b.timestamp).getTime()-new Date(a.timestamp).getTime()
            );
            return (
              <tr key={e.url}>
                {/* URL column (allow wrapping for long URLs) */}
                <td className="p-2 break-all">{e.url}</td>

                {/* Last scrape shown as the first (newest) run's timestamp */}
                <td className="p-2">{new Date(runs[0].timestamp).toLocaleString()}</td>
                
                {/* Select an "old" run for this URL */}
                <td className="p-2">
                  <select
                  // Only show a value when this row is the currently selected URL
                    value={sel.url===e.url?sel.oldId:''}
                    onChange={ev=>pick(e.url,ev.target.value,'oldId')}
                    className="border px-2 py-1"
                  >
                    <option value="">—</option>
                    {runs.map(r=>(
                      <option key={r.id} value={r.id}>
                        {new Date(r.timestamp).toLocaleString()}
                      </option>
                    ))}
                  </select>
                </td>

                {/* Select a "new" run for this URL */}
                <td className="p-2">
                  <select
                  // Only show a value when this row is the currently selected URL
                    value={sel.url===e.url?sel.newId:''}
                    onChange={ev=>pick(e.url,ev.target.value,'newId')}
                    className="border px-2 py-1"
                  >
                    <option value="">—</option>
                    {runs.map(r=>(
                      <option key={r.id} value={r.id}>
                        {new Date(r.timestamp).toLocaleString()}
                      </option>
                    ))}
                  </select>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

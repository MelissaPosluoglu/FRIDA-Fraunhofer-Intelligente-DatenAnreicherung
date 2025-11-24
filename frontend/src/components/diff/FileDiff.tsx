import React, { useState } from "react";
import type { DiffJson } from "@/types/diff";
import { SideBySideDiff } from "./SideBySideDiff";
import { Button } from "@/components/ui/button";

// Highlight word-level differences for modified lines
function wordDiff(oldLine: string, newLine: string) {
  // Split lines into tokens and run LCS (Longest Common Subsequence)
  const o = oldLine.split(/(\s+)/);
  const n = newLine.split(/(\s+)/);
  const dp: number[][] = Array.from({ length: o.length + 1 }, () => new Array(n.length + 1).fill(0));
  for (let i = o.length - 1; i >= 0; i--) {
    for (let j = n.length - 1; j >= 0; j--) {
      if (o[i] === n[j]) dp[i][j] = 1 + dp[i + 1][j + 1];
      else dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }
  // Reconstruct diff result
  let i = 0, j = 0;
  const outOld: React.ReactNode[] = []; const outNew: React.ReactNode[] = [];
  while (i < o.length && j < n.length) {
    if (o[i] === n[j]) {
      outOld.push(<span key={`o${i}`}>{o[i]}</span>);
      outNew.push(<span key={`n${j}`}>{n[j]}</span>);
      i++; j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      outOld.push(<span key={`o-${i}`} className="bg-gray-300/60 line-through rounded px-0.5">{o[i]}</span>);
      i++;
    } else {
      outNew.push(<span key={`n+${j}`} className="bg-blue-200/70 rounded px-0.5">{n[j]}</span>);
      j++;
    }
  }
  while (i < o.length) outOld.push(<span key={`o-${i}`} className="bg-gray-300/60 line-through rounded px-0.5">{o[i++]}</span>);
  while (j < n.length) outNew.push(<span key={`n+${j}`} className="bg-blue-200/70 rounded px-0.5">{n[j++]}</span>);
  return { oldParts: outOld, newParts: outNew };
}

interface UnifiedRow {
  kind: 'context' | 'added' | 'removed' | 'modified';
  oldNumber: number | null;
  newNumber: number | null;
  oldLine: string | null;
  newLine: string | null;
}

// Build unified diff rows using line-level LCS
function buildUnified(oldText: string, newText: string, showAll: boolean): UnifiedRow[] {
  const oldLines = oldText.split(/\r?\n/);
  const newLines = newText.split(/\r?\n/);
  // LCS dynamic programming
  const n = oldLines.length, m = newLines.length;
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      if (oldLines[i] === newLines[j]) dp[i][j] = 1 + dp[i + 1][j + 1]; else dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  // Walk through both texts to build diff rows
  const rows: UnifiedRow[] = [];
  let i = 0, j = 0, oNo = 1, nNo = 1;
  while (i < n && j < m) {
    if (oldLines[i] === newLines[j]) {
      rows.push({ kind: 'context', oldNumber: oNo++, newNumber: nNo++, oldLine: oldLines[i], newLine: newLines[j] });
      i++; j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      rows.push({ kind: 'removed', oldNumber: oNo++, newNumber: null, oldLine: oldLines[i], newLine: null });
      i++;
    } else {
      rows.push({ kind: 'added', oldNumber: null, newNumber: nNo++, oldLine: null, newLine: newLines[j] });
      j++;
    }
  }
  while (i < n) rows.push({ kind: 'removed', oldNumber: oNo++, newNumber: null, oldLine: oldLines[i++], newLine: null });
  while (j < m) rows.push({ kind: 'added', oldNumber: null, newNumber: nNo++, oldLine: null, newLine: newLines[j++] });

  // Merge adjacent removed+added into modified
  const merged: UnifiedRow[] = [];
  for (let k = 0; k < rows.length; k++) {
    const a = rows[k]; const b = rows[k + 1];
    if (a && b && a.kind === 'removed' && b.kind === 'added' && a.oldLine && b.newLine) {
      const sameTrim = a.oldLine.trim().replace(/^[-*+]\s*/, '') === b.newLine.trim().replace(/^[-*+]\s*/, '');
      if (sameTrim || Math.abs(a.oldLine.length - b.newLine.length) < Math.max(a.oldLine.length, b.newLine.length) * 0.5) {
        merged.push({ kind: 'modified', oldNumber: a.oldNumber, newNumber: b.newNumber, oldLine: a.oldLine, newLine: b.newLine });
        k++; continue;
      }
    }
    merged.push(a);
  }
  // If only changes should be shown, drop context lines
  if (!showAll) {
    return merged.filter(r => r.kind !== 'context');
  }
  return merged;
}

// Color classes for each diff type
const colorClasses: Record<string, string> = {
  added: 'bg-green-100',
  removed: 'bg-gray-200 line-through',
  modified: 'bg-blue-100',
  context: '',
};

// Unified diff viewer (single-column style)
const UnifiedDiff: React.FC<{ diff: DiffJson; showAll: boolean }> = ({ diff, showAll }: { diff: DiffJson; showAll: boolean }) => {
  const rows = React.useMemo(() => buildUnified(diff.oldText, diff.newText, showAll), [diff, showAll]);
  return (
    <div className="font-mono text-xs leading-5">
      {/* Header columns */}
      <div className="grid" style={{ gridTemplateColumns: '60px 60px 1fr' }}>
        <div className="sticky top-0 z-10 bg-gray-50 border-b px-2 py-1 text-[10px] font-semibold text-gray-600">Alt</div>
        <div className="sticky top-0 z-10 bg-gray-50 border-b px-2 py-1 text-[10px] font-semibold text-gray-600">Neu</div>
        <div className="sticky top-0 z-10 bg-gray-50 border-b px-2 py-1 text-[10px] font-semibold text-gray-600">Inhalt</div>
        
        {/* Render rows */}
        {rows.map((r, idx) => {
          if (r.kind === 'modified' && r.oldLine && r.newLine) {
            const { oldParts, newParts } = wordDiff(r.oldLine, r.newLine);
            return (
              <React.Fragment key={idx}>
                <div className="px-2 py-0.5 text-right text-[11px] text-gray-400">{r.oldNumber ?? ''}</div>
                <div className="px-2 py-0.5 text-right text-[11px] text-gray-400">{r.newNumber ?? ''}</div>
                <div className={`px-2 py-0.5 border-l ${colorClasses.modified}`}>
                  <div className="text-gray-700"><span className="pr-2 text-gray-500">-</span>{oldParts}</div>
                  <div className="text-gray-700 mt-0.5"><span className="pr-2 text-gray-500">+</span>{newParts}</div>
                </div>
              </React.Fragment>
            );
          }
          // Context rows (unchanged)
          if (r.kind === 'context') {
            return (
              <React.Fragment key={idx}>
                <div className="px-2 py-0.5 text-right text-[11px] text-gray-300">{r.oldNumber ?? ''}</div>
                <div className="px-2 py-0.5 text-right text-[11px] text-gray-300">{r.newNumber ?? ''}</div>
                <div className={`px-2 py-0.5 ${r.oldLine === '…' ? 'text-gray-400 italic' : 'text-gray-700'}`}>{r.oldLine}</div>
              </React.Fragment>
            );
          }
          // Added/Removed rows
          return (
            <React.Fragment key={idx}>
              <div className="px-2 py-0.5 text-right text-[11px] text-gray-400">{r.oldNumber ?? ''}</div>
              <div className="px-2 py-0.5 text-right text-[11px] text-gray-400">{r.newNumber ?? ''}</div>
              <div className={`px-2 py-0.5 border-l ${colorClasses[r.kind]}`}>{r.oldLine ?? r.newLine}</div>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

// Wrapper: allows switching between split and unified diff view
export function FileDiff({ diffJson }: { diffJson: DiffJson }) {
  const [mode, setMode] = useState<'split' | 'unified'>('split'); // current view mode
  const [showAll, setShowAll] = useState(true); // show all lines vs only changes
  return (
    <div className="border rounded-md bg-white shadow-sm">
      {/* Header with controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b bg-gray-50 px-3 py-2">
        <div className="flex items-center gap-3 text-xs text-gray-600">
          <span className="font-semibold text-gray-800">Diff Viewer</span>
          <span className="inline-flex items-center gap-1">Typ:
            <code className="px-1.5 py-0.5 bg-gray-200 rounded text-[10px] uppercase tracking-wide">{diffJson.fileType}</code>
          </span>
        </div>
        <div className="flex items-center gap-2">
          <Button size="sm" variant={mode==='split' ? 'default' : 'outline'} className="h-7 px-2 text-xs" onClick={()=>setMode('split')}>Split</Button>
          <Button size="sm" variant={mode==='unified' ? 'default' : 'outline'} className="h-7 px-2 text-xs" onClick={()=>setMode('unified')}>Unified</Button>
          <Button size="sm" variant={showAll ? 'outline':'default'} className="h-7 px-2 text-xs" onClick={()=>setShowAll(s=>!s)}>{showAll? 'Nur Änderungen':'Alle Zeilen'}</Button>
        </div>
      </div>

      {/* Diff content area */}
      <div className="max-h-[70vh] overflow-auto">
        {/* Legend */}
        <div className="sticky top-0 z-20 bg-white/90 backdrop-blur-sm border-b border-gray-200 px-3 py-1 text-[11px] flex flex-wrap gap-4 items-center font-medium">
          <span className="inline-flex items-center gap-1"><span className="w-4 h-3 rounded-sm border border-green-500 bg-green-100" /> Added</span>
          <span className="inline-flex items-center gap-1"><span className="w-4 h-3 rounded-sm border border-blue-300 bg-blue-100" /> Modified</span>
          <span className="inline-flex items-center gap-1"><span className="w-4 h-3 rounded-sm border border-gray-400 bg-gray-200" /> Deleted</span>
          <span className="ml-auto text-gray-400">Legende</span>
        </div>
        {mode === 'split' ? (
          <SideBySideDiff oldText={diffJson.oldText} newText={diffJson.newText} showAll={showAll} context={3} />
        ) : (
          <UnifiedDiff diff={diffJson} showAll={showAll} />
        )}
      </div>
      {/* Footer with current view info */}
      <div className="border-t bg-gray-50 px-3 py-2 text-[11px] text-gray-500 flex justify-between">
        <span>{mode === 'split' ? 'Side-by-side Ansicht' : 'Unified Ansicht'}</span>
  <span>{showAll ? 'Alle Zeilen' : 'Nur Änderungen'}</span>
      </div>
    </div>
  );
}

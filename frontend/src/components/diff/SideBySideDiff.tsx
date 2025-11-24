import React, { useMemo } from "react";

interface DiffRow {
  oldNumber: number | null;
  newNumber: number | null;
  oldLine: string | null;
  newLine: string | null;
  type: "context" | "added" | "removed" | "unchanged" | "modified";
}

interface Props {
  oldText: string;
  newText: string;
  showAll: boolean;
  context: number;
}

/**
* Computes a line‑wise diff via LCS (Longest Common Subsequence).
*
* @param oldLines Lines from the old version
* @param newLines Lines from the new version
* @returns List of DiffRow entries (includes the "modified" heuristic)
*/
function computeDiff(oldLines: string[], newLines: string[]): DiffRow[] {
  const n = oldLines.length;
  const m = newLines.length;

// DP table for LCS length starting at (i, j)
// dp[i][j] = LCS length of oldLines[i..] and newLines[j..]
  const dp: number[][] = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));

  // Bottom‑up fill from the end
  for (let i = n - 1; i >= 0; i--) {
    for (let j = m - 1; j >= 0; j--) {
      if (oldLines[i] === newLines[j]) dp[i][j] = 1 + dp[i + 1][j + 1];
      else dp[i][j] = Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  // Reconstruct the edit script from dp
  const rows: DiffRow[] = [];
  let i = 0,
    j = 0,
    oldNo = 1,
    newNo = 1;
  while (i < n && j < m) {
    if (oldLines[i] === newLines[j]) {
      // Lines are identical → unchanged
      rows.push({ oldNumber: oldNo++, newNumber: newNo++, oldLine: oldLines[i], newLine: newLines[j], type: "unchanged" });
      i++;
      j++;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      // Skipping an old line preserves LCS length → removed line
      rows.push({ oldNumber: oldNo++, newNumber: null, oldLine: oldLines[i], newLine: null, type: "removed" });
      i++;
    } else {
      // Skipping a new line preserves LCS length → added line
      rows.push({ oldNumber: null, newNumber: newNo++, oldLine: null, newLine: newLines[j], type: "added" });
      j++;
    }
  }

  // Tails: remaining old → removed; remaining new → added
  while (i < n) rows.push({ oldNumber: oldNo++, newNumber: null, oldLine: oldLines[i++], newLine: null, type: "removed" });
  while (j < m) rows.push({ oldNumber: null, newNumber: newNo++, oldLine: null, newLine: newLines[j++], type: "added" });
  // Post-process to detect modified pairs (removed followed by added with similar length)
  // Idea: a removed immediately followed by an added with similar length → likely a replacement
  const enhanced: DiffRow[] = [];
  for (let k = 0; k < rows.length; k++) {
    const cur = rows[k];
    const next = rows[k + 1];
    if (
      cur && next &&
      cur.type === "removed" && next.type === "added" &&
      cur.oldLine && next.newLine &&
      Math.abs(cur.oldLine.length - next.newLine.length) < Math.max(cur.oldLine.length, next.newLine.length) * 0.6
    ) {
      // Merge as a single "modified" row
      enhanced.push({
        oldNumber: cur.oldNumber,
        newNumber: next.newNumber,
        oldLine: cur.oldLine,
        newLine: next.newLine,
        type: "modified",
      });
      k++; // skip next
    } else {
      enhanced.push(cur);
    }
  }
  return enhanced;
}

export const SideBySideDiff: React.FC<Props> = ({ oldText, newText, showAll, context }) => {
  const rows = useMemo(() => {
    // Split both old and new text into arrays of lines
    const r = computeDiff(oldText.split(/\r?\n/), newText.split(/\r?\n/));

    if (showAll) {
      // If "showAll" is true → return the full diff (including unchanged lines)
      return r;
    }

    // Otherwise → return only the changed lines (added, removed, modified, context)
    return r.filter(row => row.type !== "unchanged");
  }, [oldText, newText, showAll, context]);

  return (
    <div className="w-full">
      {/* Use a 3-column grid: Old text | Marker | New text */}
      <div className="grid" style={{ gridTemplateColumns: "1fr 46px 1fr" }}>
        
        {/* Sticky headers for each column */}
        <div className="sticky top-0 z-10 bg-gray-100 border-b px-2 py-1 text-xs font-semibold text-gray-700">
          Old
        </div>
        <div className="sticky top-0 z-10 bg-gray-100 border-b px-2 py-1 text-xs font-semibold text-center text-gray-500">
          ↔
        </div>
        <div className="sticky top-0 z-10 bg-gray-100 border-b px-2 py-1 text-xs font-semibold text-gray-700">
          New
        </div>

        {/* Render each row of the diff result */}
        {rows.map((r, idx) => {
          // Base styles for line text
          const base = "whitespace-pre-wrap break-words font-mono text-[12px] leading-5";

          // Assign background colors depending on the diff type
          const colorMap: Record<string, string> = {
            unchanged: "",                  // unchanged lines → no highlight
            added: "bg-green-100",          // new lines added
            removed: "bg-gray-200",         // lines removed
            modified: "bg-blue-100",        // lines modified
            context: "bg-gray-50 text-gray-400", // surrounding context (if used)
          };

          // Marker symbol in the middle column for quick visual recognition
          const marker =
            r.type === "added"
              ? "+"
              : r.type === "removed"
              ? "-"
              : r.type === "modified"
              ? "±"
              : r.type === "context"
              ? "…"
              : "";

          return (
            <React.Fragment key={idx}>
              {/* Old text column */}
              <div className={`border-r border-gray-200 px-2 py-0.5 ${colorMap[r.type]}`}>
                <div className="flex gap-2">
                  {/* Old line number (right aligned, small font) */}
                  <span className="w-10 text-right select-none text-[11px] text-gray-400">
                    {r.oldNumber ?? ""}
                  </span>
                  {/* Old line content */}
                  <span className={base}>{r.oldLine ?? ""}</span>
                </div>
              </div>

              {/* Middle marker column (+, -, ±, …) */}
              <div
                className={`border-r border-gray-200 flex items-start justify-center px-1 py-0.5 text-xs font-semibold select-none ${colorMap[r.type]}`}
              >
                {marker}
              </div>

              {/* New text column */}
              <div className={`px-2 py-0.5 ${colorMap[r.type]}`}>
                <div className="flex gap-2">
                  {/* New line number (right aligned, small font) */}
                  <span className="w-10 text-right select-none text-[11px] text-gray-400">
                    {r.newNumber ?? ""}
                  </span>
                  {/* New line content */}
                  <span className={base}>{r.newLine ?? ""}</span>
                </div>
              </div>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
};

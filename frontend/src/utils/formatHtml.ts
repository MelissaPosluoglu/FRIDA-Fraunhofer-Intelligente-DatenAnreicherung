// src/utils/formatHtml.ts

import { html as beautifyHtml } from "js-beautify";

/**
 * Pretty-prints an HTML string so that:
 * Each tag is on its own line (using unformatted: [])
 * Indentation is 2 spaces
 * No consecutive blank lines are preserved (max_preserve_newlines: 0)
 * Finally, any remaining empty/whitespace-only lines are removed in a second pass
 */
export function formatHtml(raw: string): string {
  // 1) Run js-beautify with options that force tags onto their own lines
  //    and collapse any run of blank lines down to zero.
  const beautified = beautifyHtml(raw, {
    indent_size: 2,
    wrap_line_length: 0,
    preserve_newlines: true,
    max_preserve_newlines: 0, // do not keep any blank lines in a row
    unformatted: [], // force every HTML tag to break onto its own line
  });

  // 2) Split into lines, drop any that are purely whitespace, then re-join.
  //    This removes any leftover lines that contain only spaces/tabs.
  const filtered = beautified
    .split("\n")
    .filter((line) => line.trim() !== "")
    .join("\n");

  return filtered.trim();
}

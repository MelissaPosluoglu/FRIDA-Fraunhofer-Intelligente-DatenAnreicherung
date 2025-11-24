// src/utils/cleanHtml.ts

/**
 * Remove <script>…</script> blocks, timestamp‐style <meta> tags,
 * and any id="…digits…" attributes so they don’t generate spurious diffs.
 */
export function cleanHtml(raw: string): string {
  let s = raw.replace(
    /<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>/gi,
    ""
  );

  s = s.replace(/<meta[^>]+name="(date|last-modified|timestamp)"[^>]*>/gi, "");

  s = s.replace(/\sid="[^"]*\d+[^"]*"/g, "");

  return s;
}

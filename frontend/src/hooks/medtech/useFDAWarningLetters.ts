import { useState } from "react";
interface WarningRow {
  postedDate: string;
  issueDate: string;
  companyName: string;
  issuingOffice: string;
  excerpt: string;
  letterUrl: string;
}

/**
 * useFDAWarningLetters
 * Lightweight hook to POST filter params to your backend, receive HTML,
 * parse the FDA table rows, and expose structured data + loading/error state.
 */
export function useFDAWarningLetters() {
  const [data, setData] = useState<WarningRow[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /**
   * Fetches letters with given filters, then parses HTML into WarningRow[].
   * Expects the server to return JSON with an `html` string.
   */
  const fetchLetters = async (filters: Record<string, any>) => {
    setLoading(true);
    setError(null);

    try {
      const API_BASE = import.meta.env.VITE_API_URL;
      // Send filters to backend scraper
      const res = await fetch(`${API_BASE}/api/fda/scrape`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(filters),
      });

      if (!res.ok) throw new Error(`Status ${res.status}`);
      const data = await res.json();

      const doc = new DOMParser().parseFromString(data.html, "text/html");
      const trs = Array.from(doc.querySelectorAll("tbody tr"));

      // Map each row to a WarningRow by reading its <td> cells
      const parsed: WarningRow[] = trs.map((tr) => {
        const tds = tr.querySelectorAll("td");
        // The detail link is relative; make absolute by prefixing fda.gov
        const link = tr.querySelector("a[href]")?.getAttribute("href") || "#";
        return {
          postedDate: tds[0]?.textContent?.trim() || "",
          issueDate: tds[1]?.textContent?.trim() || "",
          companyName: tds[2]?.textContent?.trim() || "",
          issuingOffice: tds[3]?.textContent?.trim() || "",
          // Note: column indexes assume the FDA table layout; adjust if the site changes
          excerpt: tds[7]?.textContent?.trim() || "",
          letterUrl: `https://www.fda.gov${link}`,
        };
      });

      setData(parsed);
    } catch (err: any) {
       // Show a readable error in state
      setError("Fehler beim Scrapen: " + err.message);
    } finally {
      setLoading(false);
    }
  };

  return { data, loading, error, fetchLetters };
}

// src/pages/FDAScraperPage.tsx

import React, { useState } from "react";

/** Shape of one parsed row from the FDA Warning Letters table */
interface RowData {
  postedDate: string;
  issueDate: string;
  companyName: string;
  issuingOffice: string;
  excerpt: string;
  letterUrl: string;
}

const FDAScraperPage: React.FC = () => {
  // --- Form state (maps directly to backend filter parameters) ---
  const [issuingOffice, setIssuingOffice] = useState("");
  const [letterIssueRange, setLetterIssueRange] = useState("");
  const [letterType, setLetterType] = useState("");
  const [changeDateRange, setChangeDateRange] = useState("");
  const [letterIssueYear, setLetterIssueYear] = useState("");

  // --- Result table + UX state ---
  const [rows, setRows] = useState<RowData[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  /** Submit filters → POST to backend → parse HTML response into structured rows */
  const handleSubmit = async () => {
    setLoading(true);
    setError(null);
    setRows([]);

    const body = {
      issuing_office: issuingOffice,
      letter_issue_range: letterIssueRange,
      letter_type: letterType,
      change_date_range: changeDateRange,
      letter_issue_year: letterIssueYear,
      page: 0,
      page_size: 100,
    };
    const API_BASE = import.meta.env.VITE_API_URL;

    try {
      // Call backend scraper endpoint
      const res = await fetch(`${API_BASE}/api/fda/scrape`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!res.ok) throw new Error(`Server antwortete mit ${res.status}`);

      const data = await res.json();
      // Parse HTML snippet returned by backend
      const parser = new DOMParser();
      const doc = parser.parseFromString(data.html, "text/html");
      const trs = Array.from(doc.querySelectorAll("tbody tr"));

      // Convert <tr> rows → structured RowData[]
      const parsed: RowData[] = trs.map((tr) => {
        const tds = tr.querySelectorAll("td");
        const link = tr.querySelector("a[href]")?.getAttribute("href") || "#";
        return {
          postedDate: tds[0]?.textContent?.trim() || "",
          issueDate: tds[1]?.textContent?.trim() || "",
          companyName: tds[2]?.textContent?.trim() || "",
          issuingOffice: tds[3]?.textContent?.trim() || "",
          excerpt: tds[7]?.textContent?.trim() || "",
          letterUrl: `https://www.fda.gov${link}`,  // FDA returns relative → make absolute
        };
      });

      setRows(parsed);
    } catch (e: any) {
      setError("Fehler beim Scrapen: " + e.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="max-w-6xl mx-auto p-8">
      <h1 className="text-3xl font-bold mb-8">FDA Warning Letter Scraper</h1>

      {/* ─── Filter-Formular ───────────────────────────────────────── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6 mb-6">
        {/* Each field matches backend filter parameter */}
        <div>
          <label className="block font-medium mb-1">Issuing Office</label>
          <input
            type="text"
            value={issuingOffice}
            onChange={(e) => setIssuingOffice(e.target.value)}
            placeholder="z. B. CDER"
            className="w-full border rounded-lg px-4 py-2 shadow-sm"
          />
        </div>
        <div>
          <label className="block font-medium mb-1">Letter Issue Date</label>
          <select
            value={letterIssueRange}
            onChange={(e) => setLetterIssueRange(e.target.value)}
            className="w-full border rounded-lg px-4 py-2 shadow-sm"
          >
            <option value="">- Any -</option>
            <option value="1">Last 7 Days</option>
            <option value="2">Last 30 Days</option>
            <option value="3">Last 60 Days</option>
            <option value="4">Last 90 Days</option>
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Letter Type</label>
          <select
            value={letterType}
            onChange={(e) => setLetterType(e.target.value)}
            className="w-full border rounded-lg px-4 py-2 shadow-sm"
          >
            <option value="">- Any -</option>
            <option value="Response Letters">Response Letters</option>
            <option value="Closeout Letters">Closeout Letters</option>
            <option value="Response and Closeout Letters">
              Response & Closeout
            </option>
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Posted Date</label>
          <select
            value={changeDateRange}
            onChange={(e) => setChangeDateRange(e.target.value)}
            className="w-full border rounded-lg px-4 py-2 shadow-sm"
          >
            <option value="">- Any -</option>
            <option value="1">Last 7 Days</option>
            <option value="2">Last 30 Days</option>
            <option value="3">Last 60 Days</option>
            <option value="4">Last 90 Days</option>
          </select>
        </div>
        <div>
          <label className="block font-medium mb-1">Year</label>
          <select
            value={letterIssueYear}
            onChange={(e) => setLetterIssueYear(e.target.value)}
            className="w-full border rounded-lg px-4 py-2 shadow-sm"
          >
            <option value="">- Any -</option>
            {["2025", "2024", "2023", "2022", "2021", "2020"].map((y) => (
              <option key={y} value={y}>
                {y}
              </option>
            ))}
          </select>
        </div>

        {/* Submit button */}
        <div className="flex items-end">
          <button
            onClick={handleSubmit}
            disabled={loading}
            className="w-full bg-teal-500 hover:bg-teal-600 text-white font-medium px-6 py-3 rounded-lg transition-opacity disabled:opacity-50"
          >
            {loading ? "Lädt..." : "Scrapen"}
          </button>
        </div>
      </div>

      {/* Error notice */}
      {error && <p className="text-red-600 mb-6">{error}</p>}

       {/* Results table */}
      {rows.length > 0 && (
        <div className="overflow-x-auto shadow rounded-lg">
          <table className="min-w-full table-auto bg-white">
            <thead className="bg-gray-100">
              <tr>
                {[
                  "Posted Date",
                  "Issue Date",
                  "Company Name",
                  "Issuing Office",
                  "Excerpt",
                  "Actions",
                ].map((h) => (
                  <th
                    key={h}
                    className="px-6 py-3 text-left text-sm font-semibold text-gray-700"
                  >
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i} className={i % 2 === 0 ? "bg-white" : "bg-gray-50"}>
                  <td className="px-6 py-4 text-sm text-gray-800">
                    {r.postedDate}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-800">
                    {r.issueDate}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-800">
                    {r.companyName}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-800">
                    {r.issuingOffice}
                  </td>
                  <td className="px-6 py-4 text-sm text-gray-800">
                    {r.excerpt}
                  </td>
                  <td className="px-6 py-4 text-sm">
                    <a
                      href={r.letterUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-teal-600 hover:underline"
                    >
                      Letter öffnen
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
};

export default FDAScraperPage;

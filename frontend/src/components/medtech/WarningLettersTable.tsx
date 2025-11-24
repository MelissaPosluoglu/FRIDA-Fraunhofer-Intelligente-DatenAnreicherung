interface WarningRow {
  postedDate: string;     // Date when the letter was posted (formatted for display)
  issueDate: string;      // Date when the letter was issued (formatted for display)
  companyName: string;    // Company the letter is addressed to
  issuingOffice: string;  // FDA issuing office
  excerpt: string;        // Short text snippet/summary from the letter
  letterUrl: string;      // Link to the full letter
}

export default function WarningLettersTable({ rows }: { rows: WarningRow[] }) {
  // Do not render anything if there are no rows
  if (!rows.length) return null;
  return (
    <div className="overflow-x-auto shadow rounded-lg">
       {/* Table is horizontally scrollable on small screens */}
      <table className="min-w-full bg-white table-auto">
        {/* Header with a subtle teal background */}
        <thead className="bg-teal-100">
          <tr>
            {[
              "Posted Date",
              "Issue Date",
              "Company",
              "Office",
              "Excerpt",
              "Link",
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
               {/* Posted Date */}
              <td className="px-6 py-4 text-sm text-gray-800">
                {r.postedDate}
              </td>

              {/* Issue Date */}
              <td className="px-6 py-4 text-sm text-gray-800">{r.issueDate}</td>
              
              {/* Company */}
              <td className="px-6 py-4 text-sm text-gray-800">
                {r.companyName}
              </td>
              
              {/* Issuing Office */}
              <td className="px-6 py-4 text-sm text-gray-800">
                {r.issuingOffice}
              </td>
              
              {/* Short excerpt */}
              <td className="px-6 py-4 text-sm text-gray-800">{r.excerpt}</td>
              
              {/* External link to the full letter */}
              <td className="px-6 py-4 text-sm">
                <a
                  href={r.letterUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-teal-600 hover:underline"
                >
                  öffnen
                </a>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

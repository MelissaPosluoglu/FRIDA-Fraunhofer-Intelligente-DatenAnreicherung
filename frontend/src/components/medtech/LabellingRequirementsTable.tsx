interface Props {
  // Each row describes one country's source link and up to two archived versions.
  data: {
    country?: string;
    original: string;
    originalLabel: string;
    archive1?: string;
    archive1Label?: string;
    archive2?: string;
    archive2Label?: string;
  }[];
}

/**
 * Renders a simple, zebra-striped table of labelling requirements:
 * - Column 1: Country (optional)
 * - Column 2: Original link (required)
 * - Column 3–4: Optional archived versions
 */

export default function LabellingRequirementsTable({ data }: Props) {
  return (
    <section className="bg-white rounded-2xl shadow-lg p-6">
       {/* Section heading */}
      <h2 className="text-2xl font-semibold mb-4">Labelling Requirements:</h2>
      
      {/* Data table */}
      <table className="w-full border-collapse">
        <thead>
           {/* Header row with a subtle background */}
          <tr className="bg-teal-100">
            <th className="p-3 border">Country</th>
            <th className="p-3 border">Link</th>
            <th className="p-3 border">Version 1</th>
            <th className="p-3 border">Version 2</th>
          </tr>
        </thead>
        <tbody>
           {/* Use array index as key since the data has no stable id */}
          {data.map((r, i) => (
            <tr key={i} className={i % 2 ? "bg-gray-50" : ""}>
               {/* Country (optional) */}
              <td className="p-3 border">{r.country}</td>

              {/* Original link (required) */}
              <td className="p-3 border">
                <a
                  href={r.original}
                  target="_blank"
                  rel="noreferrer"
                  className="text-teal-600 hover:underline"
                >
                  {r.originalLabel}
                </a>
              </td>

              {/* Archive version 1 (optional; show en dash if missing) */}
              <td className="p-3 border">
                {r.archive1 ? (
                  <a
                    href={r.archive1}
                    target="_blank"
                    rel="noreferrer"
                    className="text-teal-600 hover:underline"
                  >
                    {r.archive1Label}
                  </a>
                ) : (
                  "–"
                )}
              </td>

               {/* Archive version 2 (optional; show en dash if missing) */}
              <td className="p-3 border">
                {r.archive2 ? (
                  <a
                    href={r.archive2}
                    target="_blank"
                    rel="noreferrer"
                    className="text-teal-600 hover:underline"
                  >
                    {r.archive2Label}
                  </a>
                ) : (
                  "–"
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

// src/components/DeviceLabelingTable.tsx

/**
 * Renders a simple table that lists an original link and up to two archive links
 * for each row. Optional properties (title, archive links) are handled gracefully.
 */
interface Props {
  data: {
    title?: string;
    original: string;
    originalLabel: string;
    archive1?: string;
    archive1Label?: string;
    archive2?: string;
    archive2Label?: string;
  }[];
}

export default function DeviceLabelingTable({ data }: Props) {
  return (
    <section className="bg-white rounded-2xl shadow-lg p-6">
      <h2 className="text-2xl font-semibold mb-4">Device Labeling:</h2>

      {/* Table with header and rows */}
      <table className="w-full border-collapse">
        <thead>
          <tr className="bg-teal-100">
            <th className="p-3 border">Title</th>
            <th className="p-3 border">Original Link</th>
            <th className="p-3 border">Archive Link 1</th>
            <th className="p-3 border">Archive Link 2</th>
          </tr>
        </thead>

        <tbody>
          {data.map((r, i) => (
            <tr
              key={i}
              // alternate row background for better readability
              className={i % 2 ? "bg-gray-50" : ""}
            >
              {/* Title cell */}
              <td className="p-3 border">{r.title}</td>

              {/* Original link (always present) */}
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

              {/* Archive 1 link if available, otherwise dash */}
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

              {/* Archive 2 link if available, otherwise dash */}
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
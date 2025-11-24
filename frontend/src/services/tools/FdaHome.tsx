// src/components/tools/FdaHome.tsx
import { Link } from 'react-router-dom'

/**
 * Landing page for FDA-related tools.
 * Provides quick navigation to:
 * - FDA Warning Letter Scraper
 * - MedTech Diff Tool
 */
export default function FdaHome() {
  return (
    <div className="p-8 space-y-6">
      {/* Page title */}
      <h1 className="text-3xl font-bold">FDA Tools</h1>

      {/* Navigation links to specific FDA tools */}
      <div className="flex gap-4">
        {/* Link to the FDA Warning Letter Scraper */}
        <Link
          to="/tools/fda/scraper"
          className="px-6 py-4 bg-teal-600 text-white rounded shadow hover:bg-teal-700"
        >
          FDA Warning Letter Scraper
        </Link>

        {/* Link to the MedTech Diff tool */}
        <Link
          to="/tools/fda/medtech"
          className="px-6 py-4 bg-gray-200 text-gray-800 rounded shadow hover:bg-gray-300"
        >
          MedTech Diff
        </Link>
      </div>
    </div>
  )
}

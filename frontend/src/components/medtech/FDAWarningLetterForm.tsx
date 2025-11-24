import { useState } from "react";

interface Props {
  // Callback invoked when the user clicks "Scrapen".
  // Receives the current filter object (shape defined by `formState` below).
  onSubmit: (filters: any) => void;
  // External loading flag to disable the submit button and show a spinner label.
  loading: boolean;
}

export default function FDAWarningLetterForm({ onSubmit, loading }: Props) {
  // Local, controlled form state. Keys mirror the expected API filter params.
const [formState, setFormState] = useState({
    issuing_office: "",     // Free-text filter, e.g., "CDER"
    letter_issue_range: "", // Preset date ranges for issue date (see <select> below)
    letter_type: "",        // Response / Closeout / Both
    change_date_range: "",  // Preset date ranges for posted/changed date
    letter_issue_year: "",  // Specific year filter
  });

  // Generic field updater to keep the state updates concise.
  const handleChange = (key: string, value: string) => {
    setFormState((prev) => ({ ...prev, [key]: value }));
  };

  return (
    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6 mb-6">
      <div>
        <label className="block font-medium mb-1">Issuing Office</label>
        <input
          type="text"
          value={formState.issuing_office}
          onChange={(e) => handleChange("issuing_office", e.target.value)}
          placeholder="z. B. CDER"
          className="w-full border rounded-lg px-4 py-2 shadow-sm"
        />
      </div>
       {/* Letter Issue Date (relative range) */}
      <div>
        <label className="block font-medium mb-1">Letter Issue Date</label>
        <select
          value={formState.letter_issue_range}
          onChange={(e) => handleChange("letter_issue_range", e.target.value)}
          className="w-full border rounded-lg px-4 py-2 shadow-sm"
        >
          <option value="">– Any –</option>
          <option value="1">Last 7 Days</option>
          <option value="2">Last 30 Days</option>
          <option value="3">Last 60 Days</option>
          <option value="4">Last 90 Days</option>
        </select>
      </div>
      {/* Letter Type */}
      <div>
        <label className="block font-medium mb-1">Letter Type</label>
        <select
          value={formState.letter_type}
          onChange={(e) => handleChange("letter_type", e.target.value)}
          className="w-full border rounded-lg px-4 py-2 shadow-sm"
        >
          <option value="">– Any –</option>
          <option value="Response Letters">Response Letters</option>
          <option value="Closeout Letters">Closeout Letters</option>
          <option value="Response and Closeout Letters">
            Response & Closeout
          </option>
        </select>
      </div>

      {/* Posted/Changed Date (relative range) */}
      <div>
        <label className="block font-medium mb-1">Posted Date</label>
        <select
          value={formState.change_date_range}
          onChange={(e) => handleChange("change_date_range", e.target.value)}
          className="w-full border rounded-lg px-4 py-2 shadow-sm"
        >
          <option value="">– Any –</option>
          <option value="1">Last 7 Days</option>
          <option value="2">Last 30 Days</option>
          <option value="3">Last 60 Days</option>
          <option value="4">Last 90 Days</option>
        </select>
      </div>
      <div>
        <label className="block font-medium mb-1">Year</label>
        <select
          value={formState.letter_issue_year}
          onChange={(e) => handleChange("letter_issue_year", e.target.value)}
          className="w-full border rounded-lg px-4 py-2 shadow-sm"
        >
          <option value="">– Any –</option>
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
          onClick={() => onSubmit(formState)}
          disabled={loading}
          className="w-full bg-teal-500 hover:bg-teal-600 text-white font-medium px-6 py-3 rounded-lg disabled:opacity-50 transition"
        >
          {loading ? "Lädt…" : "Scrapen"}
        </button>
      </div>
    </div>
  );
}

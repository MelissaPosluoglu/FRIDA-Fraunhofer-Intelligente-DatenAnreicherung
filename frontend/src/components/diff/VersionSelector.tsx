// src/components/diff/VersionSelector.tsx
import {
  Select,
  SelectTrigger,
  SelectValue,
  SelectContent,
  SelectItem,
} from "@/components/ui/select";

// Item can be either a numeric ID or an object from the backend
type Item =
  | {
      id?: number | string;
      scrape_id?: number | string;
      value?: number | string;
      job_name?: string; // job name
      created_at?: string | number | Date; // when it was created/run
    }
  | number; // raw numeric id

export default function VersionSelector({
  items,
  value,
  onChange,
  disabled,
  locale, // optional: force "de-DE" etc.
}: {
  label?: string;
  items: Item[];
  value: number | undefined;
  onChange: (v: number | undefined) => void;
  disabled?: boolean;
  locale?: string;
}) {
  const formatDateTime = (d: unknown) => {
    if (!d) return "";
    const date = new Date(d as any);
    if (isNaN(+date)) return "";
    return date.toLocaleString(locale, {
      dateStyle: "medium",
      timeStyle: "short",
    });
  };

  // Build normalized options for the dropdown
  const options = (items ?? [])
    .map((it) => {
      // Try different possible ID fields
      const rawId =
        typeof it === "number"
          ? it
          : (it as any)?.id ?? (it as any)?.scrape_id ?? (it as any)?.value;

      const idNum = Number(rawId);
      if (!Number.isFinite(idNum)) return null;

      // Compose label text: name, creation date, and ID
      const i = it as any;
      const name = i?.job_name ? String(i.job_name) : ""; // job name
      const whenText = formatDateTime(i?.created_at);

      // Build a clean, single-line label for both list and trigger
      // Example: "Homepage diff · 06.09.2025, 14:30 · #123"
      const labelParts = [
        name || `Job #${idNum}`,
        whenText || "",
        `#${idNum}`,
      ].filter(Boolean);
      const label = labelParts.join(" · ");

      return {
        idStr: String(idNum),
        idNum,
        name,
        whenText,
        label,
      };
    })
    .filter(Boolean) as Array<{
    idStr: string;
    idNum: number;
    name: string;
    whenText: string;
    label: string;
  }>;

  return (
    <Select
      // Convert numeric value to string for the Select component
      value={value !== undefined ? String(value) : undefined}
      onValueChange={(v) => onChange(v ? Number(v) : undefined)}
      disabled={disabled || options.length === 0}
    >
      <SelectTrigger
        className="w-full h-11 bg-white border-2 border-[#3A9E8F] rounded-lg shadow-md truncate"
        title={
          value !== undefined
            ? options.find((o) => o.idStr === String(value))?.label
            : undefined
        }
      >
        <SelectValue
          placeholder={options.length ? "Select version" : "No versions"}
        />
      </SelectTrigger>

      <SelectContent className="max-h-72 overflow-auto bg-white border-2 border-[#3A9E8F] rounded-lg shadow-lg">
        {options.map((o) => (
          <SelectItem
            key={o.idStr}
            value={o.idStr}
            title={o.label} // tooltip on hover
            className="truncate"
          >
            {/* Single-line, readable label. This exact text also appears in the trigger. */}
            <span className="truncate">
              <span className="font-medium">{o.name || `Job #${o.idStr}`}</span>
              {o.whenText && (
                <>
                  <span className="mx-1 text-muted-foreground">·</span>
                  <span className="tabular-nums">{o.whenText}</span>
                </>
              )}
              <span className="mx-1 text-muted-foreground">·</span>
              <span className="font-mono opacity-80">#{o.idStr}</span>
            </span>
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

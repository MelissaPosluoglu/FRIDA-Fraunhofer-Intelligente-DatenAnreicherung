// src/components/diff/DiffDisplay.tsx
import { FileDiff } from "./FileDiff";
import type { DiffJson } from "@/types/diff";

// Displays a diff view based on file type (only supports HTML and text)
export function DiffDisplay({ diffJson }: { diffJson: DiffJson }) {
  // Show error for unsupported file types
  if (diffJson.fileType !== "html" && diffJson.fileType !== "text") {
    return (
      <div className="p-4">
        <p className="text-red-600 font-medium">Unsupported file type !</p>
      </div>
    );
  }

  // Render diff viewer inside a scrollable container
  return (
    <div className="min-h-full p-4">
      <FileDiff diffJson={diffJson} />
    </div>
  );
}

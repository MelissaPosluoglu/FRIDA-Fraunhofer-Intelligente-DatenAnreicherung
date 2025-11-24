import { useState } from "react";

type CollapseProps = {
  title: React.ReactNode;   // Title can be text or any React element
  children: React.ReactNode; // Content inside the collapsible section
  defaultOpen?: boolean;     // Optional: whether section starts open
};


// ─── COLLAPSE SECTION COMPONENT ─────────────────────────────────────────────────
export function CollapseSection({ title, children, defaultOpen = false }: CollapseProps) {
  // Local state to track open/closed state
  const [open, setOpen] = useState(defaultOpen);

  return (
    <div className="space-y-2 rounded-lg border bg-white">
      {/* Header button (toggles collapse) */}
      <button
        type="button"
        className="flex w-full items-center justify-between p-4 text-left text-xl font-bold text-[#29BBA4]"
        aria-expanded={open}
        onClick={() => setOpen(o => !o)}
      >
        {/* Left side: title (can include text or icon) */}
        <span className="flex items-center gap-2">{title}</span>
        {/* Right side: arrow icon (rotates when open) */}
        <svg
          className={`h-5 w-5 text-[#29BBA4] transition-transform ${open ? "rotate-180" : ""}`}
          viewBox="0 0 20 20" fill="currentColor" aria-hidden="true"
        >
          <path
            fillRule="evenodd"
            d="M5.23 7.21a.75.75 0 011.06.02L10 11.06l3.71-3.83a.75.75 0 111.08 1.04l-4.24 4.38a.75.75 0 01-1.08 0L5.21 8.27a.75.75 0 01.02-1.06z"
            clipRule="evenodd"
          />
        </svg>
      </button>
      
      {/* Collapsible content (only visible if open) */}
      {open && <div className="border-t bg-gray-50 p-5">{children}</div>}
    </div>
  );
}

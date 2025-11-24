// src/components/sidebar/SidebarQuickLinks.tsx

import { Link } from "react-router-dom";
import { Table, FlaskConical, Settings } from "lucide-react";

export default function SidebarQuickLinks() {
  // Central definition of links: route, label, and icon component.
  // Advantage: easy to extend, single source of truth.
  const links = [
    { to: "/tools/overview", label: "Scrapping Jobs Overview", Icon: Table },
    { to: "/tools", label: "FRIDA Tools Page", Icon: Settings },
    { to: "/medtech", label: "MedTech", Icon: FlaskConical },
  ];

  return (
    // Container at the bottom of the sidebar:
    // - same background as the sidebar (bg-gray-100)
    // - top border for separation
    // - padding on x/y axis
    <div className="sticky bottom-0 z-10 bg-gray-100 border-t border-gray-200 px-3 py-3">
      {/* Vertical list of quicklinks with some spacing */}
      <div className="flex flex-col gap-2">
        {links.map(({ to, label, Icon }) => (
          // Each entry is a <Link> (client-side navigation via react-router)
          // - aria-label for screen readers
          // - subtle hover background using brand color (#EAF6F2)
          <Link
            key={to}
            to={to}
            aria-label={label}
            className="flex items-center gap-3 rounded-lg px-2 py-1.5 hover:bg-[#EAF6F2] transition"
          >
            {/* Icon badge on the left: circular, elevated background with a ring */}
            <span className="grid place-items-center w-9 h-9 rounded-full bg-white shadow ring-1 ring-[#3A9E8F]/25">
              <Icon className="w-4 h-4 text-[#2E7D73]" />
            </span>

            {/* Label text to the right of the icon in brand color */}
            <span className="text-sm font-medium text-[#2E7D73]">{label}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}

// src/components/ChatLayout.tsx
import { Outlet } from "react-router-dom";
import Sidebar from "@/components/chat/Sidebar";
import { UserProfileWidget } from "@/components/ui/UserProfileWidget";

// Main layout for chat pages
export default function ChatLayout() {
  return (
    <div className="flex h-screen relative">
      {/* Left sidebar (fixed) */}
      <Sidebar />

      {/* User profile widget at top-right */}
      <div className="fixed top-4 right-4 z-30">
        <UserProfileWidget />
      </div>

      {/* Main content area with scroll */}
      <main className="flex-1 bg-white p-10 overflow-y-auto flex flex-col">
        <Outlet />
      </main>
    </div>
  );
}

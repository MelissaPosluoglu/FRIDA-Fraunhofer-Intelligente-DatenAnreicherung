import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { LogOut, ChevronDown, MessageSquare } from "lucide-react";
import { useAuth } from "@/hooks/auth/useAuth";
import { useLogout } from "@/hooks/auth/useLogOut";

export function UserProfileWidget() {
  const { user, isAuthenticated } = useAuth();
  const { logout, isLoggingOut } = useLogout();
  const [isOpen, setIsOpen] = useState(false);
  const navigate = useNavigate();

  // Format user's join date in a readable format
  const prettyJoinDate = user?.created_at
    ? new Date(user.created_at).toLocaleDateString(undefined, {
        day: "numeric",
        month: "long",
        year: "numeric",
      })
    : null;

  // === If not logged in → show login button ===
  if (!isAuthenticated) {
    return (
      <Link to="/login">
        <button className="p-1 sm:p-2 text-[#3A9E8F]">
          <img
            src="/images/login.png"
            alt="Login Icon"
            title="Login"
            className="h-27 w-27 transition-transform duration-300 hover:scale-110 drop-shadow-[0_4px_4px_rgba(0,0,0,0.3)]"
          />
        </button>
      </Link>
    );
  }

  // === Collapsed state: only avatar + chat button ===
  if (!isOpen) {
    return (
      <div className="fixed top-4 right-4 z-30">
        {/* Avatar with online status indicator */}
        <div
          className="relative cursor-pointer"
          onClick={() => setIsOpen(true)}
        >
          <img
            src={user?.image || "/images/default-user.png"}
            alt={`${user?.username}’s avatar`}
            className="w-10 h-10 rounded-full border-2 border-white object-cover"
          />
          <span className="absolute bottom-0 right-0 block w-3 h-3 bg-green-400 border-2 border-white rounded-full" />
        </div>

        {/* Quick access chat button */}
        <button
          onClick={() => navigate("/chatPage")}
          title="Go to Chat"
          aria-label="Go to Chat"
          className="p-2 rounded-full bg-[#3A9E8F] text-white shadow-md hover:bg-[#2f7a6a] transition-colors"
        >
          <MessageSquare className="w-6 h-6" />
        </button>
      </div>
    );
  }

  // === Expanded state: full profile widget with name, join date and actions ===
  return (
    <div className="fixed top-4 right-4 z-30 flex items-center bg-gradient-to-br from-[#3A9E8F] to-[#2F7A6A] text-white px-4 py-2 rounded-full shadow-lg space-x-3">
      {/* User avatar with online status */}
      <div className="relative">
        <img
          src={user?.image || "/images/default-user.png"}
          alt={`${user?.username}’s avatar`}
          className="w-10 h-10 rounded-full border-2 border-white object-cover"
        />
        <span className="absolute bottom-0 right-0 block w-3 h-3 bg-green-400 border-2 border-white rounded-full" />
      </div>

      {/* User info: name + join date */}
      <div className="min-w-0">
        <p className="text-sm font-semibold truncate">{user?.username}</p>
        <p className="text-xs opacity-75 truncate">
          Member since {prettyJoinDate}
        </p>
      </div>

      {/* Logout button */}
      <button
        onClick={() => logout()}
        disabled={isLoggingOut}
        className="p-1 sm:p-2 rounded-full hover:bg-white/20 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-white"
        title="Logout"
        aria-label="Logout"
      >
        <LogOut className="h-4 w-4 sm:h-5 sm:w-5" />
      </button>

      {/* Collapse button (arrow up) */}
      <button
        onClick={() => setIsOpen(false)}
        className="p-1 sm:p-2 rounded-full hover:bg-white/20 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-white"
        title="Collapse"
        aria-label="Collapse"
      >
        <ChevronDown className="h-4 w-4 sm:h-5 sm:w-5 rotate-180 transition-transform" />
      </button>
    </div>
  );
}

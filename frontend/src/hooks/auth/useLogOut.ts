// src/hooks/useLogout.ts
import { useNavigate } from "react-router-dom";
import { useMutation } from "@tanstack/react-query";
import { logoutUser } from "@/services/auth/authService";
import { toast } from "sonner";
import { useAuthStore } from "@/store/useAuthStore";



function explainLogoutError(err: any): string {
  const base = "Abmelden fehlgeschlagen";
  // Offline → no internet connection
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return `${base}: Keine Internetverbindung.`;
  }
  // Try to extract status code from different error shapes (axios/fetch/custom)
  const status: number | undefined =
    err?.response?.status ?? err?.status ?? err?.cause?.status;

  // Common status-specific messages
  if (status === 400) return `${base}: Ungültige Anfrage (400).`;
  if (status === 401) return `${base}: Sitzung bereits abgelaufen (401).`;
  if (status === 403) return `${base}: Zugriff verweigert (403).`;
  if (status && status >= 500) return `${base}: Serverfehler (${status}).`;

  // Handle connection/timeout issues
  const code = err?.code ?? err?.name;
  if (code === "ECONNABORTED" || code === "AbortError") {
    return `${base}: Zeitüberschreitung.`;
  }
  if (err instanceof TypeError) {
    return `${base}: Netzwerkfehler (evtl. CORS).`;
  }
  // Fallback: unexpected error
  return `${base}: Unerwarteter Fehler.`;
}

export function useLogout() {
  // Action from the auth store to clear the user session from local state
  const { logout } = useAuthStore();

  // Router navigation for redirecting after logout
  const navigate = useNavigate();

  const mutation = useMutation({
    mutationFn: () => logoutUser(), // calls POST /auth/logout
    onSuccess: () => {
      // 1) remove user from the auth store
      logout();

      // 2) show success toast
      toast.success("Logged out successfully");

      // 3) redirect to login page
      navigate("/login");
    },
     onError: (err: any) => {
      console.error("logout failed:", err);
      toast.error(explainLogoutError(err));
    },
  });

  return {
    logout: mutation.mutate, // call this to trigger logout
    isLoggingOut: mutation.isPending, // useful for disabling the logout button or showing a spinner
  };
}

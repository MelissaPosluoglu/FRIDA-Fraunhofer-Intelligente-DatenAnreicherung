// src/hooks/auth/useLogin.ts
import { useMutation } from "@tanstack/react-query";
import { fetchInfo, loginUser } from "@/services/auth/authService";
import { toast } from "sonner";
import { useAuthStore } from "@/store/useAuthStore";


// ─── ERROR HELPERS ──────────────────────────────────────────────────────────────
function explainLoginError(err: any): string {
  const base = "Anmeldung fehlgeschlagen";

  // Offline → no internet connection
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return `${base}: Keine Internetverbindung.`;
  }

  // Extract status code from various error formats (axios / fetch / custom)
  const status: number | undefined =
    err?.response?.status ?? err?.status ?? err?.cause?.status;

  // Inspect backend error messages (common: "invalid credentials")
  const backendMsg = String(
    err?.response?.data?.message ??
    err?.data?.message ??
    err?.message ??
    ""
  ).toLowerCase();

  // Typical invalid login attempt
  if (
    status === 401 ||
    status === 400 ||
    backendMsg.includes("invalid credentials") ||
    backendMsg.includes("invalid") && backendMsg.includes("password") ||
    backendMsg.includes("passwort") ||
    backendMsg.includes("benutzername")
  ) {
    return `${base}: Benutzername oder Passwort falsch.`;
  }

  // Other status-based cases
  if (status === 403) return `${base}: Konto gesperrt oder keine Berechtigung (403).`;
  if (status === 429) return `${base}: Zu viele Versuche – bitte kurz warten.`;
  if (status && status >= 500) return `${base}: Serverfehler (${status}).`;

  // Connection issues
  const code = err?.code ?? err?.name;
  if (code === "ECONNABORTED" || code === "AbortError") return `${base}: Zeitüberschreitung.`;
  if (err instanceof TypeError) return `${base}: Netzwerkfehler (evtl. CORS).`;

  // Fallback
  return `${base}: Unerwarteter Fehler.`;
}


function explainProfileError(err: any): string {
  const base = "Profil konnte nicht geladen werden";
  // Offline → no internet connection
  if (typeof navigator !== "undefined" && !navigator.onLine) {
    return `${base}: Keine Internetverbindung.`;
  }
  const status: number | undefined =
    err?.response?.status ?? err?.status ?? err?.cause?.status;

  if (status === 401) return `${base}: Sitzung ungültig (401).`;
  if (status && status >= 500) return `${base}: Serverfehler (${status}).`;

  const code = err?.code ?? err?.name;
  if (code === "ECONNABORTED" || code === "AbortError") return `${base}: Zeitüberschreitung.`;
  if (err instanceof TypeError) return `${base}: Netzwerkfehler`;
  return `${base}.`;
}

// ─── LOGIN HOOK ─────────────────────────────────────────────────────────────────
export function useLogin() {
  const { login } = useAuthStore();

  // Mutation for handling login requests
  const mutation = useMutation({
    mutationFn: loginUser, // function that performs the login (API call)

    //  Called when login was successful
    onSuccess: async () => {
      try {
        // Fetch the user profile to update the local state
        const profile = await fetchInfo(); // User | null
        if (profile) {
          login(profile); // store user in Zustand state
        } else {
          toast.error("Profile could not be loaded – you are logged in anyway.");
        }
      } catch (e) {
        toast.error(explainProfileError(e) +" – you are logged in anyway.");
      }
      toast.success("Welcome back!");
    },

    // Called when login failed
      onError: (err: any) => {
      toast.error(explainLoginError(err));
    },
  });

  // Expose login function + mutation state
  return {
    login: mutation.mutateAsync, // function to trigger login
    isPending: mutation.isLoading, // true while login request is running
    isError: mutation.isError, // true if login failed
    error: mutation.error, // error details (if available)
  };
}

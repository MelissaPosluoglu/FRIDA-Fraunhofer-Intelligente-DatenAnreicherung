// src/hooks/auth/useAuth.ts
import { useEffect } from "react";
import { fetchInfo } from "@/services/auth/authService";
import { useAuthStore } from "@/store/useAuthStore";
import { useChatStore } from "@/store/useChatStore";
// OPTIONAL: if you added a central logout manager that also resets chat store
// import { doClientLogout } from "@/services/logoutManager";

export function useAuth() {
  const { user, login, logout } = useAuthStore();

  useEffect(() => {
    let cancelled = false;

    const validate = async () => {
      try {
        const profile = await fetchInfo(); // -> User | null (returns null on 401)
        if (cancelled) return;
        if (profile) {
          login(profile);
        } else {
          // cookie/session gone -> clear client auth (and optionally other stores)
          // await doClientLogout({ server: false }); // if you use logoutManager
          logout();
          useChatStore.getState().reset();
        }
      } catch {
        if (!cancelled) {
          // network/401 -> defensive clear
          // await doClientLogout({ server: false });
          logout();
          useChatStore.getState().reset();
        }
      }
    };

    // 1) initial check on mount
    validate();

    // 2) re-check when tab gains focus / becomes visible (session may expire while idle)
    const onFocus = () => validate();
    window.addEventListener("focus", onFocus);
    window.addEventListener("visibilitychange", onFocus);

    return () => {
      cancelled = true;
      window.removeEventListener("focus", onFocus);
      window.removeEventListener("visibilitychange", onFocus);
    };
  }, [login, logout]); // ← do NOT depend on `user` anymore

  return { user, isAuthenticated: Boolean(user) };
}

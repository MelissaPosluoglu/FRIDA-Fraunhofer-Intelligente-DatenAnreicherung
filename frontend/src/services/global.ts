// src/services/global.ts
import { useAuthStore } from "@/store/useAuthStore";
import { useChatStore } from "@/store/useChatStore";

/**
 * Wrapper around fetch that automatically:
 * - Includes credentials (cookies/session)
 * - Handles authorization errors (401 / 419) by resetting stores
 * - Throws an error if unauthorized
 */
export async function apiFetch(input: RequestInfo, init: RequestInit = {}) {
  const res = await fetch(input, { credentials: "include", ...init });

  // If session expired or unauthorized → clear auth + chat state
  if (res.status === 401 || res.status === 419) {
    useAuthStore.getState().logout();
    useChatStore.getState().reset();

    throw new Error("unauthorized");
  }

  return res; // return raw Response so caller can handle it
}

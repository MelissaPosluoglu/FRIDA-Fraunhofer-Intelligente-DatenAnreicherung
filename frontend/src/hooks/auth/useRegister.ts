// src/hooks/auth/useRegister.ts
import { useMutation } from "@tanstack/react-query";
import { registerUser } from "@/services/auth/authService";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

// Small helper to normalize different error shapes
function getErrorMessage(err: unknown): string {
  if (err instanceof Error) return err.message; // native JS error
  if (typeof err === "string") return err; // raw string error
  try {
    // Handle common API/HTTP error formats
    const anyErr = err as any;
    if (anyErr?.response?.data?.detail) return String(anyErr.response.data.detail);
    if (anyErr?.detail) return String(anyErr.detail);
    if (anyErr?.message) return String(anyErr.message);
    return JSON.stringify(anyErr); // fallback: stringify object
  } catch {
    return "Unexpected error";
  }
}

export function useRegister() {
  const navigate = useNavigate();
  // React Query mutation for handling registration requests
  const mutation = useMutation({
    mutationFn: registerUser,
    // Called when registration succeeded
    onSuccess: () => {
      toast.success("Account was successfully created! Please log in.");
      navigate("/login");
    },
    // Called when registration failed
    onError: (err: unknown) => {
      const msg = getErrorMessage(err);
      toast.error(`Registration failed: ${msg}`);
    },
  });

  // Expose register function + mutation state to consumers
  return {
    register: mutation.mutate,    // Use mutateAsync if awaiting is required
    isPending: mutation.isPending, // True while request is running
    isError: mutation.isError,     // True if registration failed
    error: mutation.error,         // Error details (if available)
  };
}

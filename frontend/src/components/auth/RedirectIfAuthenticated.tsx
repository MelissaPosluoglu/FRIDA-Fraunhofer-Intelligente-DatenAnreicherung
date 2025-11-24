import type { ReactNode } from "react"; // Type for children
import { Navigate } from "react-router-dom"; // Redirect component
import { useAuth } from "@/hooks/auth/useAuth"; // Custom hook for auth state

// Props (expects children elements)
interface Props {
  children: ReactNode;
}

// Redirects to "/" if user is authenticated,
// otherwise renders the given children (e.g. login form)
export default function RedirectIfAuthenticated({ children }: Props) {
  const { isAuthenticated } = useAuth();  // Check auth status
  if (isAuthenticated) {
    return <Navigate to="/" replace />; // Redirect to home
  }
  return <>{children}</>; // Show children if not authenticated
}

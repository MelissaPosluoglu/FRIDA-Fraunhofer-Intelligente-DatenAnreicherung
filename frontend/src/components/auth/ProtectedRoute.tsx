import { useAuth } from "@/hooks/auth/useAuth"; // Custom hook for auth state
import { Navigate } from "react-router-dom"; // Redirect component
import type { ReactNode } from "react"; // Type for children

// Props for ProtectedRoute (expects children)
interface ProtectedRouteProps {
  children: ReactNode;
}

// Protects a route: shows children if authenticated, else redirects to /login
export default function ProtectedRoute({ children }: ProtectedRouteProps) {
  const { isAuthenticated } = useAuth();  // Check auth status

  return isAuthenticated ? <>{children}</> : <Navigate to="/login" replace />;
}

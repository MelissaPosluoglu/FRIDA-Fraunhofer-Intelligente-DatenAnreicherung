import type { User } from "./user";

/** Payload for login request */
export interface LoginCredentials {
  username: string;
  password: string;
}

/** Payload for register request */
export interface RegisterPayload {
  name: string;
  email: string;
  password: string;
}

/** Generic auth response (e.g. login/logout) */
export interface AuthResponse {
  message: string;
}

/** Auth state stored in frontend (e.g. Zustand) */
export interface AuthState {
  user: User | null;        // current user or null
  login: (user: User) => void;
  logout: () => void;
}

/** Response after successful registration */
export interface RegisterSuccess {
  message: string;
}

// src/services/authService.ts

import type {
  AuthResponse,
  LoginCredentials,
  RegisterPayload,
  RegisterSuccess,
} from "@/types/auth";
import type { User } from "@/types/user";

const BASE_URL = import.meta.env.VITE_API_URL;

/**
 * Fetches the currently authenticated user's profile.
 *
 * Performs a GET request to `/users/me`, sending along the HttpOnly
 * `access_token` cookie automatically (via `credentials: "include"`).
 *
 * @returns {Promise<User | null>} the user's profile object, or null if 401
 */
export async function fetchInfo(): Promise<User | null> {
  const res = await fetch(`${BASE_URL}/users/me`, {
    method: "GET",
    credentials: "include", // ← include session cookie
    headers: {
      "Content-Type": "application/json",
    },
  });

  if (res.status === 401) {
    // not logged in
    return null;
  }
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }

  return (await res.json()) as User;
}

/**
 * Logs in a user by sending their credentials to `/auth/login`.
 *
 * On success the backend will set an HttpOnly cookie (`access_token`).
 */
export async function loginUser(
  credentials: LoginCredentials
): Promise<AuthResponse> {
  const res = await fetch(`${BASE_URL}/auth/login`, {
    method: "POST",
    credentials: "include", // ← important
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(credentials),
  });

  if (!res.ok) {
    const error = await res.text();
    throw new Error(error || "Invalid credentials!");
  }

  return (await res.json()) as AuthResponse;
}

/**
 * Registers a new user via the `/auth/register` endpoint.
 * May also set an auth cookie on success.
 */
export async function registerUser(
  data: RegisterPayload
): Promise<RegisterSuccess> {
  const res = await fetch(`${BASE_URL}/auth/register`, {
    method: "POST",
    credentials: "include", // ← include for any set-cookie
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });

  if (!res.ok) {
    const error = await res.text();
    throw new Error(error || "Registration failed");
  }

  return (await res.json()) as RegisterSuccess;
}

/**
 * Logs out the current user by calling `/auth/logout`.
 * Backend deletes the `access_token` cookie.
 */
export async function logoutUser(): Promise<void> {
  const res = await fetch(`${BASE_URL}/auth/logout`, {
    method: "POST",
    credentials: "include", // ← so cookie can be cleared
  });

  if (!res.ok) {
    throw new Error("Logout failed");
  }
}

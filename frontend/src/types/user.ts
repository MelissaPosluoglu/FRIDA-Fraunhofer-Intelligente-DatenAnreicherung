/** User object returned from backend */
export interface User {
  id: string;                 // unique user ID
  username: string;           // login/display name
  email?: string;             // optional email
  image?: string;             // optional profile picture
  role?: "user" | "admin";    // user role
  created_at: string;         // creation timestamp (ISO string)
}

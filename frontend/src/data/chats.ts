export type UseCaseType = "fda_letters" | "mietwagen" | "general" | "scraping";

// src/data/chats.ts

// Who authored a message in the transcript.
export type Sender = "user" | "assistant";

// Single chat message in a conversation.
// - `timestamp` is a Unix epoch in milliseconds (Date.now()).
// - `pending` can be used to render streaming/optimistic UI before the
//   final assistant output arrives (optional).
export interface Message {
  sender: Sender;
  text: string;
  timestamp: number;
  pending?: boolean;
  // Allow extra metadata fields (e.g., media keys)
  [key: string]: any;
}

// One conversation thread.
// - `id`: unique, stable identifier (e.g., UUID).
// - `name`: human-readable title for listing (can be first user prompt).
// - `messages`: ordered array (ascending by `timestamp` recommended).
export interface Chat {
  id: string;
  name: string;
  messages: Message[];
}

// In-memory chat store (initially empty).
// localStorage/IndexedDB or a server-side database.
export const chats: Chat[] = [];

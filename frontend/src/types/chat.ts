export type MessageRole = "user" | "assistant";

/** Extra output (e.g. from an AI crew/agent) */
export interface CrewOutput {
  crew: string;
  summary?: string;
  table?: string;
}

/** Single chat message */
export interface Message {
  role: MessageRole;            // sender role
  content: string;              // text content
  crew_output?: CrewOutput|null;// optional structured output
  created_at: string;           // timestamp (ISO string)
}

/** Request to create a new chat */
export interface ChatCreateRequest {
  title: string;
}

/** Response after creating a new chat */
export interface ChatCreateResponse {
  chatId: number;
}

/** Minimal data for navbar listing */
export interface ChatNavBarResponse {
  chatId: number;
  title: string;
}

/** Detailed chat info including history */
export interface ChatDetailsResponse {
  chatId: number;
  title: string;
  username: string;
  history: Message[];
}

/** Request to send a message in a chat */
export interface ChatRequest {
  chatId: number;
  message: string;
}

/** Response after sending a message */
export interface ChatResponse {
  chatId: number;
  title: string;
  reply?: string; // optional AI reply
  payload?: Record<string, any> | null; // structured typed payload from backend
}

/** Response after deleting a chat */
export interface ResponseMessage {
  message: string;
}

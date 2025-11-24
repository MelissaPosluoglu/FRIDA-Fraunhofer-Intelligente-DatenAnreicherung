/* eslint-disable @typescript-eslint/no-explicit-any */
// src/services/chatService.ts
import { toast } from "sonner";
import { apiFetch } from "./global";

export interface BackendMessage {
  role: "user" | "assistant";
  content: string;
  created_at: string;
  car_screenshot_key?: string;
  screenshot_data_url?: string;
  agent_gif_key?: string;
}

import type { Message } from "@/data/chats";
import type { ChatResponse } from "@/types/chat";

export interface CreateJobConfig {
  job_name: string;
  project?: string;
  label?: string;
  url: string;
  interval?: string;
  output_type?: "screenshot" | "html";
}

export interface Job {
  id: number;
  name: string;
  project?: string;
  label?: string;
  url: string;
  interval?: string;
  output_format?: string;
}

export interface Chat {
  id: string;
  name: string;
  messages: Message[];
}

const BASE_URL = import.meta.env.VITE_API_URL;

/* ===================== */
/*  Chat API Endpoints */
/* ===================== */

/**
 * Create a new chat on the server.
 * Returns an empty chat object with ID + title.
 */
export async function createChat(): Promise<Chat> {
  const res = await apiFetch(`${BASE_URL}/api/chat/new`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });

  if (!res.ok) {
    const err = await res.text();
    console.error("Error creating chat", err);
    throw new Error("Failed to create chat");
  }

  const data = await res.json();
  return {
    id: String(data.chatId),
    name: data.title,
    messages: [],
  };
}

/**
 * Fetch all available chats (only metadata, no messages).
 */
export async function fetchAllChats(): Promise<Chat[]> {
  const res = await apiFetch(`${BASE_URL}/api/chat/all`, {
    method: "GET",
    credentials: "include",
  });

  if (!res.ok) {
    console.error("Error fetching chats", await res.text());
    throw new Error("Failed to fetch chats");
  }

  const data = await res.json();
  return data.map((chat: { chatId: number; title: string }) => ({
    id: String(chat.chatId),
    name: chat.title,
    messages: [] as Message[],
  }));
}

/**
 * Fetch message history for a specific chat.
 */
export async function fetchMessages(chatId: string): Promise<Message[]> {
  const res = await apiFetch(`${BASE_URL}/api/chat/${chatId}`, {
    method: "GET",
    credentials: "include",
  });

  if (!res.ok) throw new Error(await res.text());

  const data = await res.json();

  return (data.history ?? []).map((m: BackendMessage) => ({
    sender: m.role,
    text: m.content,
    timestamp: new Date(m.created_at).getTime(),
    pending: false,
    // pass through media fields for assistant messages
    ...(m.car_screenshot_key ? { car_screenshot_key: m.car_screenshot_key } : {}),
    ...(m.screenshot_data_url ? { screenshot_data_url: m.screenshot_data_url } : {}),
    ...(m.agent_gif_key ? { agent_gif_key: m.agent_gif_key } : {}),
  }));
}

/**
 * Delete a chat permanently.
 */
export async function deleteChat(chatId: string): Promise<void> {
  const res = await apiFetch(`${BASE_URL}/api/chat/${chatId}`, {
    method: "DELETE",
    credentials: "include",
  });

  if (!res.ok) throw new Error("Chat not found.");
}

/**
 * Rename an existing chat by ID.
 */
export async function renameChat(
  chatId: string,
  newTitle: string
): Promise<void> {
  const res = await apiFetch(`${BASE_URL}/api/chat/rename`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ chatId: Number(chatId), newTitle }),
  });

  if (!res.ok) {
    console.error("Error renaming chat", await res.text());
    throw new Error("Failed to rename chat");
  }
}

/**
 * Send a message to a chat.
 * Includes multiple fallback request variants in case the backend expects different payloads.
 * Returns the assistant's reply text.
 */
export async function sendChatMessage(
  chatId: string,
  userText: string
): Promise<ChatResponse | null> {
  try {
    const res = await apiFetch(`${BASE_URL}/api/chat/`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chatId: Number(chatId), message: userText }),
    });

    // If apiFetch returns a native Response:
    if (res && typeof (res as any).ok === "boolean") {
      const r = res as Response;

      if (!r.ok) {
        const errText = await r.text().catch(() => "");
        throw new Error(errText || `Request failed (${r.status})`);
      }

      const raw = await r.text();
      if (!raw) return null;
      try {
        const data: any = JSON.parse(raw);
        return data as ChatResponse;
      } catch {
        return { chatId: Number(chatId), title: `Chat #${chatId}`, reply: raw } as ChatResponse;
      }
    }

    // If apiFetch already returned parsed JSON:
    const data: any = res as any;
    return data as ChatResponse;
  } catch (e: any) {
    toast.error(e?.message ?? "Please try again later!");
    return null;
  }
}

/* ======================== */
/* 🔧 Scraping Job Endpoint */
/* ======================== */

/**
 * Create a scraping job for a given URL/config.
 */
export async function createScrapingJob(cfg: CreateJobConfig): Promise<Job> {
  const res = await apiFetch(`${BASE_URL}/api/jobs/`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name: cfg.job_name,
      project: cfg.project,
      label: cfg.label,
      url: cfg.url,
      interval: cfg.interval,
      output_format: cfg.output_type,
    }),
  });

  if (!res.ok) {
    const text = await res.text();
    throw new Error(`Job creation failed: ${text}`);
  }

  return await res.json();
}

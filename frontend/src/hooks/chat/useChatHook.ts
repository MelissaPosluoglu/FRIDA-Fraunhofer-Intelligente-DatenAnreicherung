/* eslint-disable @typescript-eslint/no-unused-vars */
/* eslint-disable @typescript-eslint/no-explicit-any */
// src/hooks/chat/useChatHook.ts
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { useNavigate } from "react-router-dom";
import { useChatStore } from "@/store/useChatStore";
import type { Chat as StoreChat, Message as StoreMessage } from "@/data/chats";
import {
  createChat,
  fetchAllChats,
  fetchMessages,
  deleteChat as deleteChatApi,
  renameChat as renameChatApi,
  sendChatMessage,
} from "@/services/chatService";

/* ---------- small error helper ---------- */
function explain(err: unknown, prefix = "Fehler"): string {
  if (err instanceof Error && err.message) return `${prefix}: ${err.message}`;
  if (typeof err === "string") return `${prefix}: ${err}`;
  try {
    return `${prefix}: ${JSON.stringify(err)}`;
  } catch {
    return prefix;
  }
}

/* ---------- Service → Store Normalisierung ---------- */
function toStoreMessage(m: unknown): StoreMessage {
  const anyMsg = m as any;
  const base: any = {
    sender: (anyMsg?.sender ?? anyMsg?.role ?? "assistant") as StoreMessage["sender"],
    text: String(anyMsg?.text ?? anyMsg?.content ?? ""),
    timestamp:
      typeof anyMsg?.timestamp === "number" ? anyMsg.timestamp : Date.now(),
    pending: anyMsg?.pending ?? undefined,
  };
  // Preserve optional media keys if present (from server history)
  if (anyMsg?.car_screenshot_key) base.car_screenshot_key = anyMsg.car_screenshot_key;
  if (anyMsg?.screenshot_data_url) base.screenshot_data_url = anyMsg.screenshot_data_url;
  if (anyMsg?.agent_gif_key) base.agent_gif_key = anyMsg.agent_gif_key;
  return base as StoreMessage;
}

function toStoreChat(c: unknown): StoreChat {
  const anyChat = c as any;
  return {
    id:
      anyChat?.id != null
        ? String(anyChat.id)
        : anyChat?._id != null
        ? String(anyChat._id)
        : crypto.randomUUID?.() ?? Math.random().toString(36).slice(2),
    name:
      typeof anyChat?.name === "string"
        ? anyChat.name
        : typeof anyChat?.title === "string"
        ? anyChat.title
        : "Chat",
    messages: Array.isArray(anyChat?.messages)
      ? (anyChat.messages as unknown[]).map(toStoreMessage)
      : [],
  };
}

/* ---------- Store-backed Chat Hooks ---------- */

// Returns all chats from the store
export function useAllChats(): StoreChat[] {
  return useChatStore((state) => state.chats);
}

// Returns a single chat by ID (or undefined if not found)
export function useChatById(id?: string): StoreChat | undefined {
  return useChatStore((state) => (id ? state.getChatById(id) : undefined));
}

export function useAddMessage(): (
  chatId: string,
  message: StoreMessage
) => void {
  return useChatStore((state) => state.addMessage);
}

// Hook to remove a pending assistant message (loading state)
export function useRemovePendingMessage(): (chatId: string) => void {
  return useChatStore((state) => state.removePendingMessage);
}

// Hook for deleting a chat (API + store update)
export function useDeleteChat(): (chatId: string | number) => Promise<void> {
  return async (chatId) => {
    const idStr = String(chatId);
    try {
      await deleteChatApi(idStr);
      useChatStore.getState().removeChat(idStr);
      toast.success("Chat deleted 🗑️");
    } catch (err) {
      toast.error(explain(err, "Chat konnte nicht gelöscht werden") + " ❌");
      throw err;
    }
  };
}

export function useRenameChat(): (
  chatId: string,
  newName: string
) => Promise<void> {
  return async (chatId, newName) => {
    try {
      useChatStore.getState().renameChat(chatId, newName);
      await renameChatApi(chatId, newName);
      toast.success("Chat renamed ✏️");
    } catch (err) {
      toast.error(explain(err, "Chat konnte nicht umbenannt werden") + " ❌");
      throw err;
    }
  };
}

// Hook for creating a new chat (API + normalized store insertion)
export function useAddChat(): () => Promise<StoreChat> {
  return async () => {
    try {
      const apiChat = await createChat();
      const normalized = toStoreChat(apiChat);
      useChatStore.getState().addChat(normalized);
      toast.success("New chat created ✅");
      return normalized;
    } catch (err) {
      toast.error(explain(err, "Chat konnte nicht erstellt werden") + " ❌");
      throw err;
    }
  };
}

/* ---------- Server Loaders (sync API → store) ---------- */

// Load all chats from API and merge them into the store
export async function loadChatsFromServer(): Promise<void> {
  try {
    const apiChats = await fetchAllChats();
    const store = useChatStore.getState();
    apiChats.forEach((apiChat) => {
      const normalized = toStoreChat(apiChat);
      const exists = store.getChatById(normalized.id);
      if (!exists) store.addChat(normalized);
    });
  } catch (err) {
    toast.error(explain(err, "Chats konnten nicht geladen werden") + " ❌");
    throw err;
  }
}

// Load messages for a given chat and replace them in the store
export async function loadMessagesFromServer(chatId: string): Promise<void> {
  try {
    const apiMessages = await fetchMessages(chatId);
    const store = useChatStore.getState();
    const chat = store.getChatById(chatId);
    const messages: StoreMessage[] = Array.isArray(apiMessages)
      ? (apiMessages as unknown[]).map(toStoreMessage)
      : [];

    if (chat) {
      // statt: store.addChat({ ...chat, messages });
      // -> Mergen (Pendings bleiben erhalten)
      useChatStore.getState().mergeServerMessages(chatId, messages as any);
    } else {
      // wenn Chat noch nicht existiert -> anlegen
      useChatStore.getState().addChat({
        id: String(chatId),
        name: `Chat #${String(chatId).slice(-6)}`,
        messages,
      } as any);
    }
  } catch (err) {
    toast.error(
      explain(err, "Nachrichten konnten nicht geladen werden") + " ❌"
    );
    throw err;
  }
}

/* ---------- Chat Message Logic (React Query) ---------- */

// Predefined greetings handled locally (no API request needed)
const GREETINGS = [
  "hallo",
  "hi",
  "hey",
  "servus",
  "moin",
  "guten tag",
  "hello",
  "was geht",
];

type UseChatMessageProps = {
  /** allow optional to avoid crashing before route/store is ready */
  chatId?: string;
  chatTitle?: string;
};

export function useChatMessage({ chatId, chatTitle }: UseChatMessageProps) {
  const addMessage = useAddMessage();
  const removePending = useRemovePendingMessage();
  const navigate = useNavigate();

  // fallback title if none provided
  const title =
    chatTitle || (chatId ? `Chat #${String(chatId).slice(-6)}` : "Chat");

  const mutation = useMutation({
    mutationFn: async (userText: string) => {
      if (!chatId || !userText.trim()) return;

      const now = Date.now();

      // Add user message
      addMessage(chatId, { sender: "user", text: userText, timestamp: now });

      // Add a pending assistant placeholder
      addMessage(chatId, {
        sender: "assistant",
        text: "",
        pending: true,
        timestamp: now,
      });

      try {
        // GREETINGS: instant local reply
        const norm = userText.trim().toLowerCase();
        if (GREETINGS.some((g) => norm.startsWith(g))) {
          removePending(chatId);
          const text = "Hallo! Wie kann ich dir helfen? 🙂";
          addMessage(chatId, {
            sender: "assistant",
            text,
            timestamp: Date.now(),
          });

          toast.success(`Antwort für „${title}“`, {
            action: {
              label: "Öffnen",
              onClick: () => navigate(`/chatPage/${chatId}`),
            },
          });
          return;
        }

        // Server call (returns ChatResponse with payload)
        const resp = await sendChatMessage(chatId, userText);
        removePending(chatId);

        if (resp) {
          let replyText = resp.reply ?? "";
          const miet = (resp.payload as any)?.mietwagen_typed;
          // if (miet?.car_screenshot_key && !/Screenshot-Key:/i.test(replyText)) {
          //   replyText = `${replyText}\nScreenshot-Key: ${miet.car_screenshot_key}`.trim();
          // }
          // if (miet?.agent_gif_key && !/GIF-Key:/i.test(replyText)) {
          //   replyText = `${replyText}\nGIF-Key: ${miet.agent_gif_key}`.trim();
          // }
          addMessage(chatId, {
            sender: "assistant",
            text: replyText,
            timestamp: Date.now(),
            // @ts-expect-error dynamic augmentation for screenshot extraction
            car_screenshot_key: miet?.car_screenshot_key,
            screenshot_data_url: miet?.screenshot_data_url,
            // @ts-expect-error dynamic augmentation for gif
            agent_gif_key: miet?.agent_gif_key,
          });

          toast.success(`Antwort für „${title}“`, {
            action: {
              label: "Öffnen",
              onClick: () => navigate(`/chatPage/${chatId}`),
            },
          });
        }
      } catch (_err) {
        removePending(chatId);
        const errText = "Ups, da ist etwas schiefgelaufen.";
        addMessage(chatId, {
          sender: "assistant",
          text: errText,
          timestamp: Date.now(),
        });

        toast.error(`Antwort fehlgeschlagen für „${title}“`, {
          action: {
            label: "Öffnen",
            onClick: () => navigate(`/chatPage/${chatId}`),
          },
        });
      }
    },
  });

  return {
    sendMessage: mutation.mutate,
    isLoading: mutation.isLoading,
    error: mutation.error,
  };
}

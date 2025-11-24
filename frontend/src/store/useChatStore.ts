/* eslint-disable no-empty */
// src/stores/useChatStore.ts
import { create } from "zustand";
import { persist, createJSONStorage } from "zustand/middleware";
import type { Chat, Message } from "@/data/chats";

type ChatID = string | number;
const toId = (v: ChatID) => String(v);

// Dedupe key: sender|timestamp|text
const msgKey = (m: Message) =>
  `${m.sender}|${typeof m.timestamp === "number" ? m.timestamp : ""}|${
    m.text ?? ""
  }`;

// Merge server messages but KEEP local pending assistant bubbles
function mergeWithLocalPendings(
  local: Message[],
  server: Message[]
): Message[] {
  const localPendings = (local ?? []).filter(
    (m) => m.pending && m.sender === "assistant"
  );

  // Normalize server timestamps
  const serverNorm = (server ?? []).map((m) => ({
    ...m,
    timestamp: typeof m.timestamp === "number" ? m.timestamp : Date.now(),
  }));

  // Start from server (source of truth for finalized msgs)
  const base = [...serverNorm];
  const seen = new Set(base.map(msgKey));

  // Add any local pendings not present on server
  for (const p of localPendings) {
    const k = msgKey(p);
    if (!seen.has(k)) {
      base.push(p);
      seen.add(k);
    }
  }

  // Extra dedupe (defensive)
  const out: Message[] = [];
  const dSeen = new Set<string>();
  for (const m of base) {
    const k = msgKey(m);
    if (!dSeen.has(k)) {
      dSeen.add(k);
      out.push(m);
    }
  }

  // Sort chronologically (defensive)
  out.sort((a, b) => (a.timestamp ?? 0) - (b.timestamp ?? 0));
  return out;
}

/**
 * Shape of the chat store state.
 * (Everything you had, plus replace/merge helpers)
 */
interface ChatStoreState {
  chats: Chat[];

  hasHydrated: boolean;
  setHasHydrated: (h: boolean) => void;

  // getters
  getChatById: (id: ChatID) => Chat | undefined;

  // mutations
  addChat: (chat: Chat) => void; // upsert (prevents duplicates)
  removeChat: (chatId: ChatID) => void;
  renameChat: (chatId: ChatID, newName: string) => void;

  addMessage: (chatId: ChatID, message: Message) => void;
  removePendingMessage: (chatId: ChatID) => void; // removes the LAST pending assistant only

  replaceMessages: (chatId: ChatID, messages: Message[]) => void; // hard replace
  mergeServerMessages: (chatId: ChatID, serverMessages: Message[]) => void; // safe merge (keeps pendings)

  reset: () => void;
}

export const useChatStore = create<ChatStoreState>()(
  persist(
    (set, get) => ({
      chats: [],

      hasHydrated: false,
      setHasHydrated: (h) => set({ hasHydrated: h }),

      /* ---------- getters ---------- */
      getChatById: (id) => get().chats.find((c) => toId(c.id) === toId(id)),

      /* ---------- mutations ---------- */

      // Upsert (no duplicates). If chat exists: update name/messages if provided.
      addChat: (chat) =>
        set((state) => {
          const id = toId(chat.id);
          const existing = state.chats.find((c) => toId(c.id) === id);
          if (existing) {
            return {
              chats: state.chats.map((c) =>
                toId(c.id) === id
                  ? {
                      ...c,
                      name: chat.name ?? c.name ?? "Chat",
                      messages: Array.isArray(chat.messages)
                        ? chat.messages
                        : c.messages ?? [],
                    }
                  : c
              ),
            };
          }
          return {
            chats: [...state.chats, { ...chat, messages: chat.messages ?? [] }],
          };
        }),

      removeChat: (chatId) =>
        set((state) => ({
          chats: state.chats.filter((c) => toId(c.id) !== toId(chatId)),
        })),

      renameChat: (chatId, newName) =>
        set((state) => ({
          chats: state.chats.map((c) =>
            toId(c.id) === toId(chatId) ? { ...c, name: newName } : c
          ),
        })),

      // Add message (auto-create chat if missing), dedupe defensively
      addMessage: (chatId, message) =>
        set((state) => {
          const id = toId(chatId);
          const ts =
            typeof message.timestamp === "number"
              ? message.timestamp
              : Date.now();
          const msg: Message = { ...message, timestamp: ts };

          const exists = state.chats.find((c) => toId(c.id) === id);
          if (!exists) {
            return {
              chats: [
                ...state.chats,
                { id, name: `Chat #${id}`, messages: [msg] } as Chat,
              ],
            };
          }

          return {
            chats: state.chats.map((c) => {
              if (toId(c.id) !== id) return c;
              const next = [...(c.messages ?? []), msg];

              const seen = new Set<string>();
              const deduped = next.filter((m) => {
                const k = msgKey(m);
                if (seen.has(k)) return false;
                seen.add(k);
                return true;
              });

              return { ...c, messages: deduped };
            }),
          };
        }),

      // Remove ONLY the last pending assistant (keeps previous history)
      removePendingMessage: (chatId) =>
        set((state) => ({
          chats: state.chats.map((c) => {
            if (toId(c.id) !== toId(chatId)) return c;
            const msgs = [...(c.messages ?? [])];
            for (let i = msgs.length - 1; i >= 0; i--) {
              if (msgs[i].pending && msgs[i].sender === "assistant") {
                msgs.splice(i, 1);
                break;
              }
            }
            return { ...c, messages: msgs };
          }),
        })),

      // Hard replace (use rarely)
      replaceMessages: (chatId, messages) =>
        set((state) => ({
          chats: state.chats.map((c) =>
            toId(c.id) === toId(chatId)
              ? {
                  ...c,
                  messages: (messages ?? []).map((m) => ({
                    ...m,
                    timestamp:
                      typeof m.timestamp === "number"
                        ? m.timestamp
                        : Date.now(),
                  })),
                }
              : c
          ),
        })),

      // Preferred: merge server messages while keeping local pendings intact
      mergeServerMessages: (chatId, serverMessages) =>
        set((state) => ({
          chats: state.chats.map((c) =>
            toId(c.id) === toId(chatId)
              ? {
                  ...c,
                  messages: mergeWithLocalPendings(
                    c.messages ?? [],
                    serverMessages ?? []
                  ),
                }
              : c
          ),
        })),

      // Reset memory + localStorage
      reset: () => {
        set({ chats: [] });
        try {
          localStorage.removeItem("chat-storage");
        } catch {}
      },
    }),
    {
      name: "chat-storage",
      // Wrap storage to guard against QuotaExceededError and avoid noisy console errors
      storage: createJSONStorage(() => ({
        getItem: (name: string) => localStorage.getItem(name),
        setItem: (name: string, value: string) => {
          try {
            localStorage.setItem(name, value);
          } catch (e) {
            // Attempt a best-effort aggressive prune and retry once
            try {
              const parsed = JSON.parse(value) as { chats?: any[] };
              const MAX_MSGS = 10;
              const MAX_TEXT = 1000;
              if (parsed && Array.isArray(parsed.chats)) {
                const pruned = {
                  chats: parsed.chats.map((c: any) => ({
                    id: String(c?.id ?? ""),
                    name: typeof c?.name === "string" ? c.name : "Chat",
                    messages: Array.isArray(c?.messages)
                      ? (c.messages as any[])
                          .slice(-MAX_MSGS)
                          .map((m: any) => ({
                            sender: m?.sender === "user" ? "user" : "assistant",
                            text:
                              typeof m?.text === "string"
                                ? m.text.slice(0, MAX_TEXT)
                                : "",
                            timestamp:
                              typeof m?.timestamp === "number"
                                ? m.timestamp
                                : Date.now(),
                            ...(m?.pending ? { pending: true } : {}),
                            ...(m?.car_screenshot_key
                              ? { car_screenshot_key: m.car_screenshot_key }
                              : {}),
                            ...(m?.agent_gif_key
                              ? { agent_gif_key: m.agent_gif_key }
                              : {}),
                          }))
                      : [],
                  })),
                };
                localStorage.setItem(name, JSON.stringify(pruned));
                return;
              }
            } catch (_) {
              // ignore
            }
            // Swallow remaining quota errors to avoid breaking UX; the in-memory store still works
            // eslint-disable-next-line no-console
            console.warn("Persist warning: could not write chat-storage (quota?)", e);
          }
        },
        removeItem: (name: string) => localStorage.removeItem(name),
      })),
      // Persist a compact snapshot: chats metadata + last N lightweight messages without heavy fields
      partialize: (state) => {
        const MAX_MSGS = 20; // keep only the last N messages per chat
        const MAX_TEXT = 4000; // cap text length per message in persistence to avoid huge payloads

        const pruneMessage = (m: Message): Message => {
          const base: Message = {
            sender: m.sender,
            text:
              typeof m.text === "string"
                ? m.text.slice(0, MAX_TEXT)
                : "",
            timestamp: typeof m.timestamp === "number" ? m.timestamp : Date.now(),
            ...(m.pending ? { pending: true } : {}),
          };
          // Drop potentially large binary data URIs and other heavy fields from persistence
          const pruned: Record<string, any> = { ...base };
          if ("screenshot_data_url" in pruned) delete pruned["screenshot_data_url"];
          // Keep only small keys if present
          if (m.car_screenshot_key) pruned.car_screenshot_key = m.car_screenshot_key;
          if (m.agent_gif_key) pruned.agent_gif_key = m.agent_gif_key;
          return pruned as Message;
        };

        const compactChats: Chat[] = (state.chats ?? []).map((c) => ({
          id: String(c.id),
          name: c.name ?? "Chat",
          messages: (c.messages ?? [])
            .slice(-MAX_MSGS)
            .map(pruneMessage),
        }));
        return { chats: compactChats };
      },
      version: 3, // bump to apply pruning migration
      migrate: (persisted: any, version: number) => {
        // From older versions, drop heavy fields and limit message history
        if (!persisted || typeof persisted !== "object") return { chats: [] };
        try {
          const chats: any[] = Array.isArray(persisted.chats) ? persisted.chats : [];
          const MAX_MSGS = 20;
          const MAX_TEXT = 4000;
          const migrated = chats.map((c) => ({
            id: String(c?.id ?? ""),
            name: typeof c?.name === "string" ? c.name : "Chat",
            messages: Array.isArray(c?.messages)
              ? (c.messages as any[])
                  .slice(-MAX_MSGS)
                  .map((m) => {
                    const text = typeof m?.text === "string" ? m.text.slice(0, MAX_TEXT) : "";
                    const msg: Record<string, any> = {
                      sender: m?.sender === "user" ? "user" : "assistant",
                      text,
                      timestamp: typeof m?.timestamp === "number" ? m.timestamp : Date.now(),
                    };
                    if (m?.pending) msg.pending = true;
                    if (m?.car_screenshot_key) msg.car_screenshot_key = m.car_screenshot_key;
                    if (m?.agent_gif_key) msg.agent_gif_key = m.agent_gif_key;
                    // explicitly drop huge data URIs
                    // (do not copy screenshot_data_url)
                    return msg as Message;
                  })
              : [],
          }));
          return { chats: migrated };
        } catch {
          return { chats: [] };
        }
      },
      // eslint-disable-next-line @typescript-eslint/no-unused-vars
      onRehydrateStorage: () => (state, error) => {
        state?.setHasHydrated(true);
      },
    }
  )
);

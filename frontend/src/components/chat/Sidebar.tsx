// Sidebar.tsx

import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Pencil, Trash, Search } from "lucide-react";
import { toast } from "sonner";
import SidebarQuickLinks from "@/components/sidebar/SidebarQuickLinks";

import {
  useAllChats,
  useDeleteChat,
  useRenameChat,
  useAddChat,
  loadChatsFromServer,
  loadMessagesFromServer,
} from "@/hooks/chat/useChatHook";

import {
  AlertDialog,
  AlertDialogTrigger,
  AlertDialogContent,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogCancel,
  AlertDialogAction,
} from "@/components/ui/alert-dialog";

export default function Sidebar() {
  // Whether the sidebar is currently open/visible
  const [isOpen, setIsOpen] = useState(true);
  // ID of the chat currently being renamed (input visible)
  const [editingId, setEditingId] = useState<string | null>(null);
  // Temporary name while renaming a chat
  const [tempName, setTempName] = useState("");
  // ID of the chat marked for deletion (confirmation dialog)
  const [chatToDelete, setChatToDelete] = useState<string | null>(null);

  // Search UI
  const [isSearchOpen, setIsSearchOpen] = useState(false);
  const [searchTerm, setSearchTerm] = useState("");
  const searchInputRef = useRef<HTMLInputElement>(null);

  const navigate = useNavigate();

  // Hooks for chat logic
  const chats = useAllChats();
  const addChatToUI = useAddChat();
  const deleteChat = useDeleteChat();
  const renameChat = useRenameChat();

  useEffect(() => {
    // On mount: load all chats from server
    // If a chat ID is already present in the URL, load its messages immediately
    loadChatsFromServer()
      .then(() => {
        const urlChatId = location.pathname.split("/chatPage/")[1];
        if (urlChatId) {
          loadMessagesFromServer(urlChatId).catch(console.error);
        }
      })
      .catch(console.error);
  }, []);

  // Focus search when opened
  useEffect(() => {
    if (isOpen && isSearchOpen) {
      searchInputRef.current?.focus();
    }
  }, [isOpen, isSearchOpen]);

  // Deduplicated chat list (handles potential duplicates in state)
  const uniqueChats = Array.from(
    new Map(chats.map((chat) => [chat.id, chat])).values()
  );

  // Normalize strings: lower-case, remove accents, handle ß → ss
  const norm = (s: string) =>
    (s ?? "")
      .toLowerCase()
      .replace(/ß/g, "ss")
      .normalize("NFD")
      // remove diacritics
      .replace(/\p{Diacritic}/gu, "");

  // Filtered chats based on search term
  const filteredChats = useMemo(() => {
    const q = norm(searchTerm.trim());
    if (!q) return uniqueChats;
    return uniqueChats.filter((c) => norm(c.name).includes(q));
  }, [uniqueChats, searchTerm]);

  // CSS width class depending on open/closed state
  const sidebarWidthClass = isOpen ? "w-64" : "w-0";

  // Create a new chat and navigate to its page
  const handleNewChat = async () => {
    try {
      const newChat = await addChatToUI();
      navigate(`/chatPage/${newChat.id}`);
    } catch (err) {
      console.error("Fehler beim Erstellen des Chats", err);
      toast.error("Fehler beim Erstellen des Chats");
    }
  };

  // Apply renaming (trim whitespace, ignore empty)
  const handleRename = (chatId: string) => {
    const trimmed = tempName.trim();
    if (trimmed !== "") {
      renameChat(chatId, trimmed);
    }
    setEditingId(null);
  };

  // Confirm and delete chat (after dialog)
  const confirmDeleteChat = async () => {
    if (chatToDelete) {
      try {
        await deleteChat(chatToDelete);
        // After deletion: navigate away from deleted chat
        navigate("/chatPage");
      } catch {
        toast.error("Fehler beim Löschen des Chats");
      } finally {
        setChatToDelete(null);
      }
    }
  };

  return (
    <div
      className={`
        flex-shrink-0 ${sidebarWidthClass}
        bg-gray-100 h-full flex flex-col overflow-hidden
        transition-[width] duration-300 ease-in-out
      `}
    >
      {/* Toggle button (image) for expanding/collapsing sidebar */}
      <div className="absolute left-4 top-4 z-20">
        <img
          src={
            isOpen ? "/images/sidebar-open.png" : "/images/Sidebar_filled.png"
          }
          alt="Toggle Sidebar"
          className="h-8 w-8 cursor-pointer bg-transparent"
          onClick={() => setIsOpen((prev) => !prev)}
        />
      </div>

      {/* Search icon (only visible when sidebar is open) */}
      {isOpen && (
        <div className="absolute left-48 top-4 z-20">
          <Search
            className="h-8 w-12 cursor-pointer text-teal-600"
            onClick={() => setIsSearchOpen((v) => !v)}
            aria-label="Chats suchen"
            role="button"
          />
        </div>
      )}

      {isOpen && (
        <div className="mt-16 px-4 flex-1 flex flex-col">
          {/* Search input (togglable) */}
          {isSearchOpen && (
            <div className="mb-3">
              <div className="relative">
                <Search className="absolute left-2 top-2.5 h-4 w-4 text-gray-400 pointer-events-none" />
                <input
                  ref={searchInputRef}
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") {
                      if (searchTerm) {
                        setSearchTerm("");
                      } else {
                        setIsSearchOpen(false);
                      }
                    }
                  }}
                  placeholder="Chatnamen suchen…"
                  className="w-full rounded-md border border-gray-300 pl-8 pr-8 py-2 text-sm outline-none focus:ring-2 focus:ring-teal-500"
                  aria-label="Chatnamen suchen"
                />
                {searchTerm && (
                  <button
                    type="button"
                    onClick={() => setSearchTerm("")}
                    className="absolute right-2 top-2.5 text-gray-400 hover:text-gray-600"
                    aria-label="Suche löschen"
                    title="Suche löschen"
                  >
                    ×
                  </button>
                )}
              </div>
            </div>
          )}

          {/* Button: create new chat */}
          <div className="mb-4">
            <button
              onClick={handleNewChat}
              className="w-full bg-teal-600 hover:bg-teal-700 text-white py-2 rounded"
            >
              + New chat
            </button>
          </div>

          {/* Chat list area (scrollable), followed by fixed quick links */}
          <div className="flex-1 overflow-y-auto">
            <nav className="space-y-2">
              {filteredChats.map((chat) => (
                <div
                  key={chat.id}
                  className="flex justify-between items-center"
                >
                  {/* If chat is being renamed: show input field */}
                  {editingId === chat.id ? (
                    <input
                      type="text"
                      value={tempName}
                      onChange={(e) => setTempName(e.target.value)}
                      onBlur={() => handleRename(chat.id)}
                      onKeyDown={(e) =>
                        e.key === "Enter" && handleRename(chat.id)
                      }
                      autoFocus
                      className="flex-1 border rounded px-1 text-sm"
                    />
                  ) : (
                    // Normal case: show link to chat
                    <Link
                      to={`/chatPage/${chat.id}`}
                      className="block text-gray-800 hover:text-teal-600 cursor-pointer pl-2 truncate flex-1"
                    >
                      ▸ {chat.name}
                    </Link>
                  )}

                  {/* Actions per chat: rename (pencil) & delete (trash) */}
                  <div className="flex gap-1 ml-2">
                    <button
                      onClick={() => {
                        setTempName(chat.name);
                        setEditingId(chat.id);
                      }}
                      aria-label="Chat umbenennen"
                      title="Chat umbenennen"
                    >
                      <Pencil className="w-4 h-4 text-gray-500 hover:text-teal-600" />
                    </button>

                    {/* Delete dialog with confirmation */}
                    <AlertDialog>
                      <AlertDialogTrigger asChild>
                        <button
                          onClick={() => setChatToDelete(chat.id)}
                          aria-label="Chat löschen"
                          title="Chat löschen"
                        >
                          <Trash className="w-4 h-4 text-gray-500 hover:text-red-600" />
                        </button>
                      </AlertDialogTrigger>
                      <AlertDialogContent>
                        <AlertDialogHeader>
                          <AlertDialogTitle>Chat löschen?</AlertDialogTitle>
                          <AlertDialogDescription>
                            Dieser Chat wird dauerhaft gelöscht. Diese Aktion
                            kann nicht rückgängig gemacht werden.
                          </AlertDialogDescription>
                        </AlertDialogHeader>
                        <AlertDialogFooter>
                          <AlertDialogCancel>Abbrechen</AlertDialogCancel>
                          <AlertDialogAction onClick={confirmDeleteChat}>
                            Löschen
                          </AlertDialogAction>
                        </AlertDialogFooter>
                      </AlertDialogContent>
                    </AlertDialog>
                  </div>
                </div>
              ))}
            </nav>

            {filteredChats.length === 0 && searchTerm.trim() !== "" && (
              <p className="px-2 py-3 text-sm text-gray-500">
                Keine Chats gefunden.
              </p>
            )}
          </div>

          {/* Quick Links: always visible at the bottom of sidebar */}
          <SidebarQuickLinks />
        </div>
      )}
    </div>
  );
}

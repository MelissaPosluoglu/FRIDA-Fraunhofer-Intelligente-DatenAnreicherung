// frontend/src/components/chat/ChatInput.tsx

import React, { useState } from "react";
import { Input } from "@/components/ui/input";
import { Send } from "lucide-react";
import { useChatMessage } from "@/hooks/chat/useChatHook";

interface ChatInputProps {
  chatId?: string; // ID of the chat (optional)
  name?: string;
  inputValue?: string; // Controlled value from parent (optional)
  setInputValue?: (value: string) => void; // Setter for controlled value (optional)
}

export default function ChatInput({
  chatId,
  name,
  inputValue,
  setInputValue,
}: ChatInputProps) {
  // Internal state if no controlled value is passed
  const [internalText, setInternalText] = useState("");
  // Decide which state to use (controlled vs internal)
  const text = inputValue !== undefined ? inputValue : internalText;
  const setText = setInputValue || setInternalText;

  // Hook to send messages
  const { sendMessage, isLoading } = useChatMessage({ chatId, chatTitle: name });

  // Send message if valid
  const handleSend = () => {
    if (!chatId || !text.trim()) return;
    sendMessage(text.trim());
    setText("");
  };

  // Send on Enter (without Shift)
  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  return (
    <div className="mt-auto pt-6 bg-white border-t border-gray-200 p-4">
      <div className="relative flex items-center">
        {/* Input field */}
        <Input
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={handleKeyDown}
          className="pl-12 pr-12 py-3 rounded-lg w-full"
          placeholder="Nachricht eingeben…"
          disabled={isLoading}
        />
        {/* Send icon on the right */}
        <Send
          className={`absolute right-4 h-5 w-5 text-teal-600 cursor-pointer ${
            isLoading ? "opacity-50" : ""
          }`}
          onClick={handleSend}
        />
      </div>
    </div>
  );
}

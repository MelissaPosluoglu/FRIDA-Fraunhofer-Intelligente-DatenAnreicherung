import { useNavigate } from "react-router-dom";
import WelcomeChatScreen from "@/components/chat/WelcomeChatScreen";
import { toast } from "sonner";
import { useAddChat } from "@/hooks/chat/useChatHook"; 


// Landing page for the chat feature. Shows the welcome screen with use-cases.
// When a use-case is clicked, a new chat is created and opened.
export default function ChatIndexPage() {
  const navigate = useNavigate();
  const createChat = useAddChat();

  // Handle click on a use-case example
  const handlePick = async (text: string) => {
    try {
      // 1) Create a new empty chat via API/hook
      const newChat = await createChat();

      // 2) Navigate to chat page with initial prompt in state
      navigate(`/chatPage/${newChat.id}`, {
        state: { initialPrompt: text.trim() },
      });
    } catch (e) {
      console.error(e);
      toast.error("Konnte keinen neuen Chat erstellen.");
    }
  };

  // Show Welcome screen, forward handler so clicking creates & opens a chat
  return <WelcomeChatScreen onPick={handlePick} />;
}

import { X } from "lucide-react";
import type { Conversation } from "../../types";
import MenuButton from "./MenuButton";

interface HeaderProps {
  conversation: Conversation | null;
  onClose: () => void;
}

const ChatHeader: React.FC<HeaderProps> = ({ conversation, onClose }) => {
  if (!conversation?.id) return null;

  return (
    <header className="border-b border-border">
      <div className="mx-auto flex w-full max-w-3xl items-center gap-2 px-5 py-3">
        <MenuButton />
        <h2 className="flex-1 truncate text-lg font-semibold">
          {conversation.title || (
            <span className="italic text-muted">Nueva conversación</span>
          )}
        </h2>
        <button
          onClick={onClose}
          className="btn-icon"
          title="Cerrar conversación"
          aria-label="Cerrar conversación"
        >
          <X className="size-5" />
        </button>
      </div>
    </header>
  );
};
export default ChatHeader;

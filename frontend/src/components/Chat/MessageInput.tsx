import { useState } from "react";

import { Send, Loader } from "lucide-react";
interface MessageInputProps {
  handleSend: (message: string) => void;
  isLoading: boolean;
}

const MessageInput: React.FC<MessageInputProps> = ({
  handleSend,
  isLoading,
}) => {
  const [input, setInput] = useState("");

  const send = () => {
    const trimmed = input.trim();
    if (!trimmed) return;

    handleSend(trimmed);
    setInput("");
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    send();
  };

  const handleKeyDown = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  };

  return (
    <div className="w-full pb-4 pt-2">
      <form
        onSubmit={handleSubmit}
        className="mx-auto flex w-full max-w-3xl items-end gap-2 px-5"
      >
        <textarea
          rows={1}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Escribe tu mensaje..."
          disabled={isLoading}
          className="input flex-1 resize-none"
        />
        <button
          type="submit"
          disabled={isLoading}
          className="btn-primary h-10.5"
          aria-label="Enviar"
        >
          {!isLoading && <Send className="size-4" />}
          {isLoading && <Loader className="size-4 animate-spin" />}
        </button>
      </form>
    </div>
  );
};
export default MessageInput;

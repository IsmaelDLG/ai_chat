import { useLayoutEffect, useRef, useState } from "react";

import { Send, Loader } from "lucide-react";
import { MAX_MESSAGE_LENGTH } from "../../config";
import useToastStore from "../../state/toastStore";

interface MessageInputProps {
  handleSend: (message: string) => void;
  isLoading: boolean;
}

const MessageInput: React.FC<MessageInputProps> = ({
  handleSend,
  isLoading,
}) => {
  const [input, setInput] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  // Ajusta la altura al contenido en cada cambio (también al vaciarse tras
  // enviar). El tope lo pone max-h-48 en CSS; a partir de ahí hay scroll.
  useLayoutEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) return;
    textarea.style.height = "auto";
    // scrollHeight no incluye el borde (offsetHeight - clientHeight)
    const border = textarea.offsetHeight - textarea.clientHeight;
    textarea.style.height = `${textarea.scrollHeight + border}px`;
  }, [input]);

  const send = () => {
    const trimmed = input.trim();
    if (!trimmed) return;
    // Se avisa sin vaciar el campo, para que no se pierda el texto
    if (trimmed.length > MAX_MESSAGE_LENGTH) {
      useToastStore
        .getState()
        .push(
          `El mensaje es demasiado largo (máximo ${MAX_MESSAGE_LENGTH.toLocaleString("es")} caracteres).`,
        );
      return;
    }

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
          ref={textareaRef}
          rows={1}
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Escribe tu mensaje..."
          aria-label="Mensaje"
          disabled={isLoading}
          className="input max-h-48 flex-1 resize-none overflow-y-auto"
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

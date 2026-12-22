import { useEffect, useRef, useState } from "react";
import type { Message } from "../../types";
import MessageItem from "./MessageItem";

interface MessagesListProps {
  conversationId: number;
  messages: Message[];
  isLoading: boolean;
}

const MessagesList: React.FC<MessagesListProps> = ({
  conversationId,
  messages,
  isLoading,
}) => {
  const messagesListRef = useRef<HTMLDivElement>(null);
  const previousConversationId = useRef<number | null>(null);

  useEffect(() => {
    const element = messagesListRef.current;

    if (!element) return;
    if (messages.length === 0) return;

    const conversationChanged =
      previousConversationId.current !== conversationId;
    element.scrollTo({
      top: element.scrollHeight,
      behavior: conversationChanged ? "auto" : "smooth",
    });

    previousConversationId.current = conversationId;
  }, [messages, conversationId]);

  const [showTopGradient, setShowTopGradient] = useState(false);
  const [showBottomGradient, setShowBottomGradient] = useState(false);

  const handleMessagesScroll = (e: React.UIEvent<HTMLDivElement>) => {
    const element = e.currentTarget;

    const hasMoreAbove = element.scrollTop > 0;

    const hasMoreBelow =
      element.scrollTop + element.clientHeight < element.scrollHeight - 1;

    setShowTopGradient(hasMoreAbove);
    setShowBottomGradient(hasMoreBelow);
  };

  return (
    <div
      id="messagesListContainer"
      className="mx-auto flex min-h-0 w-full max-w-3xl flex-grow"
    >
      {/*
        role="log": los lectores de pantalla anuncian los mensajes nuevos.
        aria-busy mientras llega la respuesta, para que se lea una vez
        completa y no a trozos. tabIndex permite hacer scroll con el teclado.
      */}
      <div
        id="messagesList"
        ref={messagesListRef}
        onScroll={handleMessagesScroll}
        role="log"
        aria-label="Mensajes"
        aria-live="polite"
        aria-busy={isLoading}
        tabIndex={0}
        className="h-full w-full overflow-y-auto px-5 focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-primary"
      >
        {/* Gradient superior */}
        <div className="sticky top-0 z-10 h-0 pointer-events-none" aria-hidden="true">
          {showTopGradient && (
            <div className="absolute top-0 left-0 right-0 h-12 bg-linear-to-b from-surface to-transparent" />
          )}
        </div>

        <ul className="flex w-full flex-col">
          {messages.map((message) => (
            <MessageItem
              key={
                message.id ??
                `${message.conversationId}-${message.createdAt.getTime()}`
              }
              message={message}
            />
          ))}
        </ul>

        {/* Gradient inferior */}
        <div className="sticky bottom-0 z-10 h-0 pointer-events-none" aria-hidden="true">
          {showBottomGradient && (
            <div className="absolute bottom-0 left-0 right-0 h-12 bg-linear-to-t from-surface to-transparent" />
          )}
        </div>
      </div>
    </div>
  );
};

export default MessagesList;

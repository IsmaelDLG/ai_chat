import MessageInput from "./MessageInput";
import MessagesList from "./MessagesList";

import useConversationStore from "../../state/conversationsStore";
import useMessageStore from "../../state/messagesStore";
import { useEffect } from "react";
import ChatHeader from "./Header";
import StartConversation from "./StartConversation";
import MenuButton from "./MenuButton";


function Chat() {

  const conversation = useConversationStore((state) => state.current);
  const clearConversation = useConversationStore((state) => state.set);
  const createConversation = useConversationStore((state) => state.add);
  const generateConversationTitle = useConversationStore((state) => state.generateTitle);

  const clearMessages = useMessageStore((state) => state.clear);
  const sendMessage = useMessageStore((state) => state.send);
  const getMessages = useMessageStore((state) => state.getByConversationId);
  const isLoading = useMessageStore((state) => state.loading);

  const messages = useMessageStore((state) => state.messages);

  useEffect(() => {
    if (conversation) {
      getMessages(conversation.id);
      return;
    }

    clearMessages();
  }, [conversation, getMessages, clearMessages]);

  const handleSendMessage = (message: string) => {
    if (conversation?.id) sendMessage(conversation.id, message);
  };

  const handleCloseConversation = () => {
    clearConversation();
  };

  const handleCreateConversation = () => {
    createConversation("");
  }

  // Genera el título cuando la conversación abierta no tiene y ya existe una
  // respuesta del asistente guardada (id != null) de esa misma conversación.
  useEffect(() => {
    if (!conversation || conversation.title || isLoading) return;
    const hasSavedAnswer = messages.some(
      (m) =>
        m.conversationId === conversation.id &&
        m.role === "assistant" &&
        m.id !== null,
    );
    if (hasSavedAnswer) generateConversationTitle(conversation.id);
  }, [conversation, messages, isLoading, generateConversationTitle])


  return (
    <main className="flex min-w-0 flex-1 flex-col">
      {conversation?.id && <>
      <ChatHeader
        conversation={conversation}
        onClose={handleCloseConversation}
      />
      <MessagesList conversationId={conversation?.id} messages={messages} isLoading={isLoading} />
      <MessageInput handleSend={handleSendMessage} isLoading={isLoading} />
      </>}
      {!conversation?.id && <>
        {/* En móvil, barra superior con el botón de menú */}
        <div className="px-5 py-3 md:hidden">
          <MenuButton />
        </div>
        <StartConversation onSubmit={handleCreateConversation} />
      </>}
    </main>
  );
};
export default Chat;

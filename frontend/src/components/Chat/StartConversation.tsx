import { MessageSquarePlus } from "lucide-react";

interface StartConversationProps {
  onSubmit: () => void;
}

const StartConversation: React.FC<StartConversationProps> = ({ onSubmit }) => {
  const handleOnSubmit = (e: React.SubmitEvent<HTMLFormElement>) => {
    e.preventDefault();
    onSubmit();
  };
  return (
    <form
      onSubmit={handleOnSubmit}
      className="flex flex-grow flex-col items-center justify-center gap-4 p-5 text-center"
    >
      <h1 className="text-2xl font-semibold">¿En qué puedo ayudarte?</h1>
      <p className="text-muted">
        Elige una conversación de la lista o empieza una nueva.
      </p>
      <button type="submit" className="btn-primary">
        <MessageSquarePlus className="size-5" /> Nueva conversación
      </button>
    </form>
  );
};

export default StartConversation;

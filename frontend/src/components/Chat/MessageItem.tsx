import Markdown, { type Components } from "react-markdown";
import rehypeHighlight from "rehype-highlight";
import remarkGfm from "remark-gfm";
import type { Message } from "../../types";
import CodeBlock from "./CodeBlock";

interface MessageItemProps {
  message: Message;
}

// Ajustes de algunos elementos del markdown:
// - los enlaces se abren en otra pestaña sin dar acceso a esta ventana
// - las tablas anchas tienen scroll horizontal en lugar de desbordar la burbuja
// - los bloques de código llevan botón de copiar
const markdownComponents: Components = {
  pre: ({ children }) => <CodeBlock>{children}</CodeBlock>,
  a: ({ href, children }) => (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  ),
  table: ({ children }) => (
    <div className="overflow-x-auto">
      <table>{children}</table>
    </div>
  ),
};

const MessageItem: React.FC<MessageItemProps> = ({ message }) => {
  const { content, role, createdAt } = message;
  const isUser = role === "user";

  return (
    <li className={`flex ${isUser ? "justify-end" : "justify-start"} my-2`}>
      <div
        className={`max-w-[80%] min-w-0 rounded-2xl px-4 py-3 ${
          isUser
            ? "bg-primary text-primary-contrast"
            : "border border-border bg-surface-muted"
        }`}
      >
        {/* Quién habla, solo para lectores de pantalla */}
        <span className="sr-only">{isUser ? "Tú:" : "Asistente:"}</span>
        {isUser ? (
          <p className="whitespace-pre-wrap">{content}</p>
        ) : (
          // react-markdown no interpreta HTML incrustado (protege frente a XSS)
          <div className="prose prose-zinc max-w-none dark:prose-invert prose-a:text-accent prose-pre:overflow-x-auto">
            <Markdown
              remarkPlugins={[remarkGfm]}
              rehypePlugins={[rehypeHighlight]}
              components={markdownComponents}
            >
              {content}
            </Markdown>
          </div>
        )}
        <span
          className={`mt-1 block text-right text-xs ${
            isUser ? "text-primary-contrast/85" : "text-muted"
          }`}
        >
          {createdAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
        </span>
      </div>
    </li>
  );
};

export default MessageItem;

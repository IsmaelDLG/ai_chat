import type { Conversation } from "../../types"

interface ConversationItemProps {
    conversation: Conversation,
    isActive: boolean,
    onSelect: (id: number) => void
}

export const ConversationItem: React.FC<ConversationItemProps> = ({ conversation, isActive, onSelect }) => {
    const { id, title } = conversation

    return (
        <li>
            <button
                onClick={() => onSelect(id)}
                aria-current={isActive ? "true" : undefined}
                className={`w-full truncate rounded-lg px-3 py-2 text-left transition-colors focus-visible:outline-2 focus-visible:outline-primary ${
                    isActive
                        ? "bg-primary-soft font-medium text-accent"
                        : "hover:bg-surface-hover"
                }`}
            >
                {/* Mientras no se genere el título se muestra un texto genérico.
                    Activa: color de acento, el gris no llega al contraste mínimo. */}
                {title || (
                    <span className={`italic ${isActive ? "" : "text-muted"}`}>Nueva conversación</span>
                )}
            </button>
        </li>
    )
}

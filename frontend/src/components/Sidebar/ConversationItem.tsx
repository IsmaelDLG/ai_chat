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
                className={`w-full truncate rounded-lg px-3 py-2 text-left transition-colors ${
                    isActive
                        ? "bg-primary-soft font-medium text-primary"
                        : "hover:bg-surface-hover"
                }`}
            >
                {/* Mientras no se genere el título se muestra un texto genérico */}
                {title || <span className="italic text-muted">Nueva conversación</span>}
            </button>
        </li>
    )
}

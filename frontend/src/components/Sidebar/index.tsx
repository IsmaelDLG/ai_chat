import { LogOut, MessageSquare, RotateCcw, User } from "lucide-react"
import ConversationList from "./ConversationList"
import useConversationStore from "../../state/conversationsStore";
import useAuthStore from "../../state/authStore";


function Sidebar() {
    const onReload = useConversationStore((state) => state.getAll);
    const username = useAuthStore((state) => state.session?.githubUsername);
    const logout = useAuthStore((state) => state.logout);

    return (
        <aside className="flex w-72 shrink-0 flex-col border-r border-border bg-surface-muted">
            <header className="flex items-center justify-between border-b border-border px-4 py-3">
                <div className="flex items-center gap-2">
                    <MessageSquare className="size-5 text-primary" />
                    <h2 className="text-lg font-semibold">Conversaciones</h2>
                </div>
                <button onClick={onReload} className="btn-icon" title="Recargar" aria-label="Recargar">
                    <RotateCcw className="size-4" />
                </button>
            </header>
            <div className="flex-1 overflow-y-auto">
                <ConversationList />
            </div>
            {/* Usuario con sesión iniciada y botón para cerrarla */}
            <footer className="flex items-center justify-between border-t border-border px-4 py-3">
                <div className="flex min-w-0 items-center gap-2">
                    <User className="size-5 shrink-0 text-muted" />
                    <span className="truncate text-sm font-medium">{username}</span>
                </div>
                <button onClick={logout} className="btn-icon" title="Cerrar sesión" aria-label="Cerrar sesión">
                    <LogOut className="size-4" />
                </button>
            </footer>
        </aside>
    )
}

export default Sidebar

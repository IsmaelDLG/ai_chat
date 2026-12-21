import { Clock, LogOut, RotateCcw, User } from "lucide-react"
import ConversationList from "./ConversationList"
import useConversationStore from "../../state/conversationsStore";
import useAuthStore from "../../state/authStore";


function Sidebar() {
    const onReload = useConversationStore((state) => state.getAll);
    const username = useAuthStore((state) => state.session?.githubUsername);
    const logout = useAuthStore((state) => state.logout);

    return (
        <aside className="w-100 flex flex-col border-r border-gray-300">
            <header className="flex items-center justify-between mx-4  border-b border-gray-300">
                <div className="flex items-center gap-2 px-4 py-4">
                    <Clock />
                    <h2 className="text-gray-900 font-bold text-3xl">Recent</h2>
                </div>
                <button onClick={onReload} title="Recargar">
                    <RotateCcw />
                </button>
            </header>
            <div className="flex-1 overflow-y-auto">
                <ConversationList />
            </div>
            {/* Usuario con sesión iniciada y botón para cerrarla */}
            <footer className="flex items-center justify-between mx-4 px-4 py-3 border-t border-gray-300">
                <div className="flex items-center gap-2 min-w-0 text-gray-900">
                    <User className="shrink-0" />
                    <span className="truncate font-medium">{username}</span>
                </div>
                <button onClick={logout} title="Cerrar sesión" aria-label="Cerrar sesión">
                    <LogOut />
                </button>
            </footer>
        </aside>
    )
}

export default Sidebar

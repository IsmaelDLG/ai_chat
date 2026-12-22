import { useEffect, useRef } from "react";
import { LogOut, MessageSquare, RotateCcw, User, X } from "lucide-react"
import ConversationList from "./ConversationList"
import useConversationStore from "../../state/conversationsStore";
import useAuthStore from "../../state/authStore";
import useUiStore from "../../state/uiStore";


function Sidebar() {
    const onReload = useConversationStore((state) => state.getAll);
    const username = useAuthStore((state) => state.session?.githubUsername);
    const logout = useAuthStore((state) => state.logout);
    const isOpen = useUiStore((state) => state.sidebarOpen);
    const close = useUiStore((state) => state.closeSidebar);

    const closeButtonRef = useRef<HTMLButtonElement>(null);

    // En móvil, al abrir el panel el foco pasa a él y Escape lo cierra.
    // Al cerrarse, el foco vuelve a donde estaba (el botón de menú).
    useEffect(() => {
        if (!isOpen) return;
        const previousFocus = document.activeElement as HTMLElement | null;
        closeButtonRef.current?.focus();

        const handleKeyDown = (event: KeyboardEvent) => {
            if (event.key === "Escape") close();
        };
        document.addEventListener("keydown", handleKeyDown);
        return () => {
            document.removeEventListener("keydown", handleKeyDown);
            previousFocus?.focus();
        };
    }, [isOpen, close]);

    return (
        <>
            {/* Fondo oscurecido detrás del panel (solo móvil); al pulsarlo se cierra */}
            {isOpen && (
                <div
                    className="fixed inset-0 z-30 bg-overlay/50 md:hidden"
                    onClick={close}
                    aria-hidden="true"
                />
            )}
            {/*
              Móvil: panel superpuesto que entra desde la izquierda. "invisible"
              lo saca también del orden de tabulación cuando está cerrado.
              Escritorio (md): columna fija, siempre visible.
            */}
            <aside
                id="sidebar"
                aria-label="Conversaciones"
                className={`fixed inset-y-0 left-0 z-40 flex w-72 max-w-[85vw] shrink-0 flex-col border-r border-border bg-surface-muted transition-[translate,visibility] duration-200 md:visible md:static md:translate-x-0 ${
                    isOpen ? "visible translate-x-0" : "invisible -translate-x-full"
                }`}
            >
                <header className="flex items-center justify-between border-b border-border px-4 py-3">
                    <div className="flex items-center gap-2">
                        <MessageSquare className="size-5 text-accent" />
                        <h2 className="text-lg font-semibold">Conversaciones</h2>
                    </div>
                    <div className="flex items-center">
                        <button onClick={onReload} className="btn-icon" title="Recargar" aria-label="Recargar">
                            <RotateCcw className="size-4" />
                        </button>
                        <button ref={closeButtonRef} onClick={close} className="btn-icon md:hidden" title="Cerrar" aria-label="Cerrar conversaciones">
                            <X className="size-4" />
                        </button>
                    </div>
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
        </>
    )
}

export default Sidebar

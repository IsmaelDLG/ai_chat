import { create } from "zustand";
import { getSession, logout } from "../api/auth";
import { setAuthErrorHandler } from "../api/client";
import type { Session } from "../types";
import useConversationStore from "./conversationsStore";
import useMessageStore from "./messagesStore";

// loading: comprobando la sesión
// anonymous: sin sesión, hay que hacer login
// unauthorized: sesión válida pero la cuenta de GitHub no está permitida
// authorized: puede usar el chat
// error: no se pudo contactar con la API
export type AuthStatus =
  | "loading"
  | "anonymous"
  | "unauthorized"
  | "authorized"
  | "error";

interface AuthStore {
  status: AuthStatus;
  session: Session | null;
  check: () => Promise<void>;
  logout: () => Promise<void>;
}

// Borra los datos del chat en memoria al cerrar o perder la sesión.
const clearChatState = () => {
  useConversationStore.setState({ current: null, conversations: [] });
  useMessageStore.setState({ messages: [], loading: false });
};

const useAuthStore = create<AuthStore>((set) => ({
  status: "loading",
  session: null,
  check: async () => {
    try {
      const session = await getSession();
      if (!session) {
        clearChatState();
        set({ status: "anonymous", session: null });
        return;
      }
      if (!session.authorized) clearChatState();
      set({
        status: session.authorized ? "authorized" : "unauthorized",
        session,
      });
    } catch (error) {
      console.error("Error al comprobar la sesión:", error);
      set({ status: "error", session: null });
    }
  },
  logout: async () => {
    try {
      await logout();
    } catch (error) {
      // Aunque falle (p. ej. la sesión ya había caducado) se limpia el estado local.
      console.error("Error al cerrar sesión:", error);
    }
    clearChatState();
    set({ status: "anonymous", session: null });
  },
}));

// Si cualquier petición devuelve 401/403, se vuelve a comprobar la sesión
// para mostrar la pantalla adecuada (login o cuenta no autorizada).
setAuthErrorHandler(() => {
  void useAuthStore.getState().check();
});

export default useAuthStore;

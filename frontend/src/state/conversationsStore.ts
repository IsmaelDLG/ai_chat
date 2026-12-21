import { create } from "zustand";
import type { Conversation, ConversationCreate } from "../types";
import {
  fetchConversations,
  createConversation,
  generateTitle,
} from "../api/conversations";

interface ConversationStore {
  current: Conversation | null;
  conversations: Conversation[];
  getAll: () => Promise<void>;
  add: (title: string) => Promise<void>;
  set: (conversationId: number | void) => void;
  generateTitle: (conversationId: number) => Promise<void>;
}

// IDs de conversaciones cuyo título ya se ha pedido en esta sesión del navegador
const titleRequested = new Set<number>();

const useStore = create<ConversationStore>((set) => ({
  current: null,
  conversations: [],
  getAll: async () => {
    const conversations = await fetchConversations();
    if (conversations)
      set({
        conversations,
      });
  },
  add: async (title: string) => {
    const conversationDTO: ConversationCreate = {
      title,
    };
    const conversation = await createConversation(conversationDTO);
    if (conversation) {
      set((state) => ({
        conversations: [conversation, ...state.conversations],
        current: conversation
      }))
    }
  },
  set: (conversationId: number | void) => {
    if (conversationId === null) {
      set({ current: null });
      return;
    }

    set((state) => ({
      current:
        state.conversations.find(({ id }) => id === conversationId) ?? null,
    }));
  },
  generateTitle: async (conversationId: number) => {
    // Un solo intento por conversación: evita peticiones duplicadas mientras
    // hay una en curso y bucles de reintentos si el backend falla.
    if (titleRequested.has(conversationId)) return;
    titleRequested.add(conversationId);

    const updated = await generateTitle(conversationId);
    if (!updated) return;

    set((state) => ({
      // Solo se actualiza la conversación abierta si sigue siendo la misma
      // (el usuario puede haber cambiado de conversación mientras tanto).
      current: state.current?.id === updated.id ? updated : state.current,
      conversations: [
        updated,
        ...state.conversations.filter((c) => c.id !== updated.id),
      ],
    }));
  },
}));

export default useStore;

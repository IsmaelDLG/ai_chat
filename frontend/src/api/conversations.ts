import type {
  Conversation,
  ConversationCreate,
  ConversationResponse,
} from "../types";
import { api } from "./client";
import { reportError } from "../state/toastStore";

const conversationAdapter = (response: ConversationResponse): Conversation => {
  const result: Conversation = {
    id: response.id,
    title: response.title,
    createdAt: new Date(response.created_at),
    updatedAt: new Date(response.updated_at),
  };
  return result;
};

export const fetchConversations = async (): Promise<Conversation[] | void> => {
  try {
    const { data } = await api.get<ConversationResponse[]>("/conversations");
    return data.map((d) => conversationAdapter(d));
  } catch (error) {
    reportError("No se pudieron cargar las conversaciones.", error);
  }
};

export const createConversation = async (
  dto: ConversationCreate,
): Promise<Conversation | void> => {
  try {
    const { data } = await api.post<ConversationResponse>(
      "/conversations",
      dto,
    );
    return conversationAdapter(data);
  } catch (error) {
    reportError("No se pudo crear la conversación.", error);
  }
};

export const generateTitle = async (conversationId: number): Promise<Conversation | void> => {
  try {
    const { data } = await api.put<ConversationResponse>(`/conversations/${conversationId}/title/generate`, {})
    return conversationAdapter(data);
  } catch (error) {
    reportError("No se pudo generar el título de la conversación.", error);
  }
};


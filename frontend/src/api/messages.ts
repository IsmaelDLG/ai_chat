import type { Message, MessageResponse } from "../types";
import { API_BASE_URL } from "../config";
import { api, notifyAuthError } from "./client";
import { reportError } from "../state/toastStore";

type StreamMessageResponse = Omit<MessageResponse, "id"> & { id: number | null };

const messageAdapter = (data: StreamMessageResponse): Message => {
  const result: Message = {
    id: data.id,
    conversationId: data.conversation_id,
    role: data.role,
    content: data.content,
    createdAt: new Date(data.created_at),
  };
  return result;
};

export const saveMessage = async (
  conversationId: number,
  content: string,
): Promise<Message> => {
  const { data } = await api.post<MessageResponse>(
    `/conversations/${conversationId}/messages`,
    { content },
  );
  return messageAdapter(data);
};

export const generateMessageResponse = async (
  messageId: number,
): Promise<Message> => {
  const { data } = await api.post<MessageResponse>(
    `/messages/${messageId}/response`,
  );
  return messageAdapter(data);
};

export const streamMessageResponse = async (
  messageId: number,
  onChunk: (message: Message) => void,
): Promise<Message> => {
  // fetch no envía cookies a otros orígenes por defecto: "include" garantiza
  // que la cookie de sesión viaje también si la API está en otro dominio.
  const response = await fetch(
    `${API_BASE_URL}/messages/${messageId}/response/sse`,
    { method: "POST", credentials: "include" },
  );
  if (!response.ok) {
    notifyAuthError(response.status);
    // status permite distinguir después los errores de sesión (401/403)
    throw Object.assign(new Error(`Error en el stream: ${response.statusText}`), {
      status: response.status,
    });
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error("El servidor no devolvió un stream de mensajes.");
  }

  const decoder = new TextDecoder();
  let buffer = "";
  let savedResponse: Message | undefined;

  let previousChunk: Message | null = null;
  const processLine = (line: string) => {
    if (!line.trim()) return;
    const message = messageAdapter(
      JSON.parse(line) as StreamMessageResponse,
    );
    if (previousChunk && message.id === null) {
      message.content = previousChunk.content + message.content;
    }
    onChunk(message);
    if (message.id !== null) savedResponse = message;
    previousChunk = message;
  };

  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    lines.forEach(processLine);
    if (done) break;
  }
  processLine(buffer);

  if (!savedResponse) {
    throw new Error("El stream terminó sin un mensaje de respuesta guardado.");
  }
  return savedResponse;
};

export const getMessages = async (conversationId: number): Promise<Message[] | void> => {
    try {
        const { data } = await api.get<MessageResponse[]>(`/conversations/${conversationId}/messages`)
        return data.map(d => messageAdapter(d))
    } catch (error) {
      reportError("No se pudieron cargar los mensajes.", error);
    }
}
import axios from "axios";
import { API_BASE_URL } from "../config";
import type { Session, SessionResponse } from "../types";
import { api } from "./client";

const sessionAdapter = (data: SessionResponse): Session => ({
  githubUserId: data.github_user_id,
  githubUsername: data.github_username,
  authorized: data.authorized,
});

// URL a la que se navega (no es una petición AJAX) para iniciar el login.
export const githubLoginUrl = `${API_BASE_URL}/auth/github/login`;

// Devuelve la sesión actual, o null si no hay sesión (401).
// Cualquier otro error se propaga para mostrarlo en pantalla.
export const getSession = async (): Promise<Session | null> => {
  try {
    const { data } = await api.get<SessionResponse>("/auth/session");
    return sessionAdapter(data);
  } catch (error) {
    if (axios.isAxiosError(error) && error.response?.status === 401)
      return null;
    throw error;
  }
};

export const logout = async (): Promise<void> => {
  await api.post("/auth/logout");
};

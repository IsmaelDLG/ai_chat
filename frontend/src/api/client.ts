import axios from "axios";
import { API_BASE_URL } from "../config";

export const api = axios.create({
  baseURL: API_BASE_URL,
  // Envía la cookie de sesión (HttpOnly) en cada petición.
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
  },
});

// Manejador que se ejecuta cuando la API responde 401/403. Lo registra el
// store de autenticación para no crear una dependencia circular entre módulos.
let authErrorHandler: (() => void) | null = null;

export const setAuthErrorHandler = (handler: () => void) => {
  authErrorHandler = handler;
};

export const notifyAuthError = (status: number | undefined) => {
  if (status === 401 || status === 403) authErrorHandler?.();
};

api.interceptors.response.use(
  (response) => response,
  (error) => {
    // Las rutas /auth/* gestionan sus propios errores (evita bucles al
    // comprobar la sesión desde el propio manejador).
    const isAuthRoute = error.config?.url?.startsWith("/auth/");
    if (axios.isAxiosError(error) && !isAuthRoute)
      notifyAuthError(error.response?.status);
    return Promise.reject(error);
  },
);

// URL base de la API. Por defecto "/api" (mismo origen que el frontend):
// en desarrollo el proxy de Vite la redirige al backend, y en producción
// lo hará el servidor que sirva el frontend. Se puede sobrescribir con
// VITE_API_BASE_URL si la API vive en otro dominio.
export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "/api";

// Máximo de caracteres por mensaje: igual que MAX_MESSAGE_LENGTH del backend
export const MAX_MESSAGE_LENGTH = 20_000;

import { create } from "zustand";

export interface Toast {
  id: number;
  message: string;
}

interface ToastStore {
  toasts: Toast[];
  push: (message: string) => void;
  dismiss: (id: number) => void;
}

// Tiempo que se muestra cada aviso antes de cerrarse solo
const TOAST_DURATION_MS = 5000;

let nextId = 1;

const useToastStore = create<ToastStore>((set, get) => ({
  toasts: [],
  push: (message: string) => {
    // No se repite un aviso idéntico que ya está en pantalla
    if (get().toasts.some((toast) => toast.message === message)) return;

    const id = nextId++;
    set((state) => ({ toasts: [...state.toasts, { id, message }] }));
    setTimeout(() => get().dismiss(id), TOAST_DURATION_MS);
  },
  dismiss: (id: number) => {
    set((state) => ({ toasts: state.toasts.filter((toast) => toast.id !== id) }));
  },
}));

// Los 401/403 ya los gestiona el store de autenticación (vuelve a la pantalla
// de login), así que no se muestra un aviso por ellos.
const isAuthError = (status: number | undefined): boolean =>
  status === 401 || status === 403;

const getStatus = (error: unknown): number | undefined =>
  (error as { status?: number })?.status ??
  (error as { response?: { status?: number } })?.response?.status;

// Registra el error en consola y muestra un aviso legible al usuario.
export const reportError = (message: string, error: unknown) => {
  console.error(message, error);
  const status = getStatus(error);
  if (isAuthError(status)) return;
  // 429: cuota o límite de peticiones, tanto del backend como de nginx
  useToastStore
    .getState()
    .push(
      status === 429
        ? "Has alcanzado el límite de uso. Espera un poco e inténtalo de nuevo."
        : message,
    );
};

export default useToastStore;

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
const isAuthError = (error: unknown): boolean => {
  const status =
    (error as { status?: number })?.status ??
    (error as { response?: { status?: number } })?.response?.status;
  return status === 401 || status === 403;
};

// Registra el error en consola y muestra un aviso legible al usuario.
export const reportError = (message: string, error: unknown) => {
  console.error(message, error);
  if (!isAuthError(error)) useToastStore.getState().push(message);
};

export default useToastStore;

import { create } from "zustand";

// Estado de la interfaz que no depende de la API.
// sidebarOpen solo tiene efecto en pantallas pequeñas: en escritorio la barra
// lateral está siempre visible.
interface UiStore {
  sidebarOpen: boolean;
  openSidebar: () => void;
  closeSidebar: () => void;
}

const useUiStore = create<UiStore>((set) => ({
  sidebarOpen: false,
  openSidebar: () => set({ sidebarOpen: true }),
  closeSidebar: () => set({ sidebarOpen: false }),
}));

export default useUiStore;

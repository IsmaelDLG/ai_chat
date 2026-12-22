import { Menu } from "lucide-react";
import useUiStore from "../../state/uiStore";

// Botón que abre la barra lateral en móvil (oculto en escritorio)
function MenuButton() {
  const sidebarOpen = useUiStore((state) => state.sidebarOpen);
  const openSidebar = useUiStore((state) => state.openSidebar);

  return (
    <button
      onClick={openSidebar}
      className="btn-icon md:hidden"
      title="Abrir conversaciones"
      aria-label="Abrir conversaciones"
      aria-controls="sidebar"
      aria-expanded={sidebarOpen}
    >
      <Menu className="size-5" />
    </button>
  );
}

export default MenuButton;

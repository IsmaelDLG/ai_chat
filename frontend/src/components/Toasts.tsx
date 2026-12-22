import { CircleAlert, X } from "lucide-react";
import useToastStore from "../state/toastStore";

// Avisos de error en la esquina superior derecha. aria-live hace que los
// lectores de pantalla anuncien cada aviso nuevo.
function Toasts() {
  const toasts = useToastStore((state) => state.toasts);
  const dismiss = useToastStore((state) => state.dismiss);

  return (
    <div
      aria-live="assertive"
      className="pointer-events-none fixed inset-x-4 top-4 z-50 flex flex-col items-end gap-2 sm:left-auto"
    >
      {toasts.map((toast) => (
        <div
          key={toast.id}
          role="alert"
          className="pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border border-danger/30 bg-surface p-3 shadow-lg"
        >
          <CircleAlert className="mt-0.5 size-5 shrink-0 text-danger" aria-hidden="true" />
          <p className="flex-1 text-sm">{toast.message}</p>
          <button
            onClick={() => dismiss(toast.id)}
            className="btn-icon -m-1 p-1"
            aria-label="Cerrar aviso"
          >
            <X className="size-4" />
          </button>
        </div>
      ))}
    </div>
  );
}

export default Toasts;

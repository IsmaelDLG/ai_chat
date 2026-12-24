import { LoaderCircle, LogIn, LogOut, MessageSquare, RotateCcw } from "lucide-react";
import { githubLoginUrl } from "../../api/auth";
import useAuthStore from "../../state/authStore";

// El backend vuelve con ?auth_error=unauthorized si la cuenta de GitHub no está
// permitida (en ese caso no crea sesión).
const loginDenied =
  new URLSearchParams(window.location.search).get("auth_error") ===
  "unauthorized";

// Pantalla que se muestra mientras no hay una sesión autorizada.
function AuthScreen() {
  const status = useAuthStore((state) => state.status);
  const session = useAuthStore((state) => state.session);
  const check = useAuthStore((state) => state.check);
  const logout = useAuthStore((state) => state.logout);

  return (
    <main className="flex h-screen flex-col items-center justify-center gap-6 bg-surface-muted p-4 text-center">
      <div className="flex items-center gap-3">
        <MessageSquare className="size-8 text-accent" />
        <h1 className="text-3xl font-semibold">AI Chat</h1>
      </div>

      {status === "loading" && (
        <LoaderCircle className="animate-spin text-muted" aria-label="Cargando" />
      )}

      {status === "anonymous" && (
        <>
          <p className="text-muted">
            {loginDenied
              ? "Esa cuenta de GitHub no tiene acceso a esta aplicación."
              : "Inicia sesión para continuar."}
          </p>
          {/* Navegación completa: el backend redirige a GitHub y vuelve aquí */}
          <a href={githubLoginUrl} className="btn-primary">
            <LogIn className="size-5" /> Entrar con GitHub
          </a>
        </>
      )}

      {status === "unauthorized" && (
        <>
          <p className="text-muted">
            La cuenta <strong>{session?.githubUsername}</strong> no tiene acceso a
            esta aplicación.
          </p>
          <button onClick={logout} className="btn-primary">
            <LogOut className="size-5" /> Cerrar sesión
          </button>
        </>
      )}

      {status === "error" && (
        <>
          <p className="text-muted">No se pudo conectar con el servidor.</p>
          <button onClick={check} className="btn-primary">
            <RotateCcw className="size-5" /> Reintentar
          </button>
        </>
      )}
    </main>
  );
}

export default AuthScreen;

import { LoaderCircle, LogIn, LogOut, RotateCcw } from "lucide-react";
import { githubLoginUrl } from "../../api/auth";
import useAuthStore from "../../state/authStore";

// Pantalla que se muestra mientras no hay una sesión autorizada.
function AuthScreen() {
  const status = useAuthStore((state) => state.status);
  const session = useAuthStore((state) => state.session);
  const check = useAuthStore((state) => state.check);
  const logout = useAuthStore((state) => state.logout);

  const buttonClass =
    "flex items-center gap-2 px-6 py-3 font-bold text-white bg-gray-900 rounded-md hover:bg-gray-700";

  return (
    <main className="flex flex-col items-center justify-center gap-6 h-screen text-center p-4">
      <h1 className="text-4xl font-bold text-gray-900">AI Chat</h1>

      {status === "loading" && (
        <LoaderCircle className="animate-spin text-gray-500" aria-label="Cargando" />
      )}

      {status === "anonymous" && (
        <>
          <p className="text-gray-600">Inicia sesión para continuar.</p>
          {/* Navegación completa: el backend redirige a GitHub y vuelve aquí */}
          <a href={githubLoginUrl} className={buttonClass}>
            <LogIn /> Entrar con GitHub
          </a>
        </>
      )}

      {status === "unauthorized" && (
        <>
          <p className="text-gray-600">
            La cuenta <strong>{session?.githubUsername}</strong> no tiene acceso a
            esta aplicación.
          </p>
          <button onClick={logout} className={buttonClass}>
            <LogOut /> Cerrar sesión
          </button>
        </>
      )}

      {status === "error" && (
        <>
          <p className="text-gray-600">No se pudo conectar con el servidor.</p>
          <button onClick={check} className={buttonClass}>
            <RotateCcw /> Reintentar
          </button>
        </>
      )}
    </main>
  );
}

export default AuthScreen;

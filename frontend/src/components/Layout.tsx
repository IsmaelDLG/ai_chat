import { useEffect } from 'react'
import useAuthStore from '../state/authStore'
import AuthScreen from './Auth/AuthScreen'
import Chat from './Chat'
import Sidebar from './Sidebar'
import Toasts from './Toasts'

function Layout() {
  const status = useAuthStore((state) => state.status)
  const checkSession = useAuthStore((state) => state.check)

  // Comprueba la sesión al cargar la aplicación (p. ej. al volver de GitHub)
  useEffect(() => {
    checkSession()
  }, [checkSession])

  // El chat solo se monta con sesión autorizada, así no se lanzan
  // peticiones a la API que fallarían con 401.
  if (status !== 'authorized') return <AuthScreen />

  return (
    // h-dvh: alto visible real en móvil (descontando las barras del navegador)
    <div className="flex h-dvh">
      <Sidebar />
      <Chat />
      <Toasts />
    </div>
  )
}

export default Layout

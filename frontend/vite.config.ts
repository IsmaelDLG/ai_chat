import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Destino del proxy /api en desarrollo. En Docker Compose apunta al
// servicio "backend"; en local, al backend levantado con uvicorn.
const apiProxyTarget = process.env.VITE_PROXY_TARGET ?? "http://localhost:8000";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    dedupe: ["react", "react-dom"],
  },
  server: {
    proxy: {
      // Se conserva la cabecera Origin del navegador para que el backend
      // pueda validarla contra CORS_ORIGINS (protección CSRF).
      "/api": {
        target: apiProxyTarget,
      },
    },
  },
});

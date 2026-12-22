# Frontend en producción

El frontend se sirve con **nginx** (imagen `nginxinc/nginx-unprivileged`, sin root, puerto `8080`). La imagen se construye con la última etapa del `frontend/Dockerfile`:

| Etapa | Uso |
| --- | --- |
| `dev` | Servidor de Vite con recarga en caliente (`compose.yaml`) |
| `build` | `npm ci` + `npm run build` → `/app/dist` |
| `production` | nginx sirviendo `dist` y haciendo de proxy de `/api` (por defecto, y la que publica la CI) |

La configuración de nginx está en `frontend/nginx/default.conf.template`. Al arrancar, la imagen sustituye `${API_UPSTREAM}` (por defecto `http://backend:8000`).

## Qué hace nginx

- **SPA**: cualquier ruta que no sea un fichero devuelve `index.html`.
- **Caché**: `/assets/*` (nombres con hash) un año; `index.html` siempre se revalida.
- **Proxy `/api/`** → `API_UPSTREAM`, con `X-Forwarded-*`, sin buffer (`proxy_buffering off`) para el streaming NDJSON y `proxy_read_timeout 300s` para respuestas lentas del LLM. La cabecera `Origin` del navegador se reenvía sin cambios para la protección CSRF del backend.
- **Cabeceras de seguridad** (solo a nivel `server`; un `add_header` en un `location` anularía la herencia):
  - `Content-Security-Policy`: todo desde el propio origen, sin scripts ni estilos inline. `style-src-attr 'unsafe-inline'` permite la alineación de columnas de las tablas GFM. `frame-ancestors 'none'` impide incrustar la app.
  - `X-Content-Type-Options: nosniff`, `Referrer-Policy: same-origin`, `Permissions-Policy` restrictiva.
  - `server_tokens off`.
  - **HSTS** no se pone aquí: lo debe poner el ingress de Azure, que es quien termina TLS (milestone 13).

## Probar en local

```powershell
$env:FRONTEND_URL = "http://localhost:8080"
$env:CORS_ORIGINS = "http://localhost:8080"
$env:GITHUB_CALLBACK_URL = "http://localhost:8080/api/auth/github/callback"
# Solo para pruebas locales: la IP del contenedor nginx cambia en cada arranque
$env:FORWARDED_ALLOW_IPS = "*"
docker compose --env-file backend/.env -f compose.yaml -f compose.production.yaml up --build
```

Abrir <http://localhost:8080>. La OAuth App de GitHub debe tener registrada esa callback URL. Los navegadores aceptan cookies `Secure` en `http://localhost`, así que el login funciona sin HTTPS.

## Opción A (por defecto): mismo dominio

El navegador solo habla con `https://<dominio>`; nginx reenvía `/api` al backend, que no necesita ser público.

Variables del backend:

```dotenv
FRONTEND_URL=https://<dominio>
CORS_ORIGINS=https://<dominio>
GITHUB_CALLBACK_URL=https://<dominio>/api/auth/github/callback
AUTH_COOKIE_SECURE=true
AUTH_COOKIE_SAMESITE=lax
# IPs del proxy de confianza (el contenedor nginx / ingress). Evitar * si el
# backend es accesible sin pasar por ese proxy.
FORWARDED_ALLOW_IPS=<ips del proxy>
```

- La cookie de sesión es de primera parte, así que `SameSite=Lax` basta y ayuda contra CSRF.
- El frontend se construye con el valor por defecto `VITE_API_BASE_URL=/api`.
- La CSP `connect-src 'self'` ya cubre las llamadas a la API.

## Opción B: dominios separados

Por ejemplo `https://app.<dominio>` (frontend) y `https://api.<dominio>` (backend expuesto directamente).

1. Construir el frontend apuntando a la API:
   ```powershell
   docker build --build-arg VITE_API_BASE_URL=https://api.<dominio>/api -t frontend ./frontend
   ```
2. Añadir el origen de la API a la CSP en `default.conf.template`: `connect-src 'self' https://api.<dominio>`. El bloque `location /api/` deja de usarse (se puede quitar).
3. Backend:
   ```dotenv
   FRONTEND_URL=https://app.<dominio>
   CORS_ORIGINS=https://app.<dominio>
   GITHUB_CALLBACK_URL=https://api.<dominio>/api/auth/github/callback
   AUTH_COOKIE_SECURE=true
   AUTH_COOKIE_SAMESITE=none   # el backend exige Secure con none
   ```

Si ambos subdominios comparten dominio registrable (`<dominio>`), las peticiones son *same-site* y `lax` también funcionaría; `none` solo es imprescindible con dominios totalmente distintos (p. ej. dos `*.azurecontainerapps.io`, que está en la Public Suffix List). En ese caso algunos navegadores bloquean cookies de terceros, por lo que la opción A es la recomendada.

## Secretos y datos en el navegador

- El frontend no guarda nada en `localStorage`, `sessionStorage` ni cookies propias: la sesión es la cookie HttpOnly del backend.
- Las variables `VITE_*` acaban en el bundle público: nunca poner secretos en ellas.
- `.env*` está en `.gitignore` y en `frontend/.dockerignore`.

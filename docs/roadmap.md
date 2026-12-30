# AI Chat — Roadmap y estado del proyecto

> **Estado:** milestones 1 a 14 completados. Todo lo que falta por hacer está en el
> [Milestone 15 — Pendiente](#milestone-15--pendiente).

## Resumen general

Este repositorio está orientado a construir un chat de IA full-stack con una base sólida en backend, una interfaz ligera en frontend y una evolución gradual hacia una aplicación más robusta en producción.

La estrategia ha sido primero validar la funcionalidad real del sistema, después añadir persistencia, streaming, contenedores, integración con IA y finalmente automatización y despliegue cloud.

La arquitectura actual del proyecto se compone de:

- Backend con FastAPI
- Frontend con React + Vite
- Base de datos PostgreSQL
- Integración con Ollama o un LLM compatible
- Contenedores con Docker Compose
- CI/CD con GitHub Actions y despliegue automático en Azure Container Apps

---

## Milestones completados

### Milestone 1 — Base del backend

Se estableció la base técnica del proyecto:

- creación del repositorio
- estructura inicial del monorepo
- entorno virtual de Python
- instalación de FastAPI y Uvicorn
- creación de `requirements.txt`
- implementación de la aplicación principal
- documentación Swagger en `/docs`

También se añadió el primer health check:

- `GET /health` devuelve `{"status": "ok"}`
- test automatizado validando el endpoint

### Milestone 2 — Estructura del backend

Se definió una organización limpia que separa responsabilidades:

- `api/routes/` → endpoints HTTP
- `services/` → lógica de negocio
- `core/` → configuración y utilidades
- `models/` y `dataaccess/` → persistencia
- `tests/` → validación funcional

La idea era mantener una arquitectura simple y clara, sin introducir complejidad innecesaria antes de tener funcionalidad real.

### Milestone 3 — POST /api/chat

Se implementó el primer endpoint de chat con contrato estable:

```json
{
  "message": "¿Qué es Docker?",
  "conversation_id": null
}
```

Respuesta inicial:

```json
{
  "response": "Has dicho: ¿Qué es Docker?"
}
```

Esto permitió validar:

- validación automática con Pydantic
- endpoint funcional con FastAPI
- tests básicos del API
- flujo inicial del chat sin IA aún integrada

### Milestone 4 — Integración con LLM local

Se decidió conectar el backend a un servidor Ollama externo en la red local, en lugar de depender de una instalación local del modelo.

Objetivo principal:

- comprobar conectividad a Ollama
- listar modelos disponibles
- elegir uno para desarrollo
- configurar la URL del modelo y el nombre del modelo en variables de entorno
- sustituir la respuesta simulada por una respuesta real del LLM

Se implementó el cliente de Ollama y se mantuvo el contrato del endpoint sin romper compatibilidad.

### Milestone 5 — Conversaciones persistentes

Con el LLM ya operativo, se añadió memoria conversacional:

- creación y recuperación de conversaciones
- modelo `Conversation`
- modelo `Message`
- almacenamiento en PostgreSQL
- migraciones con Alembic
- guardado de mensajes del usuario y del asistente
- recuperación del historial para dar contexto al LLM

Esto fue un cambio clave porque el sistema dejó de ser una simple IA sin memoria y pasó a mantener conversaciones reales.

### Milestone 6 — Streaming de respuestas

Se implementó streaming desde el modelo hasta el frontend para que la respuesta aparezca progresivamente en lugar de esperarse completamente.

Flujo:

```text
LLM
  ↓
token
ChatService
  ↓
FastAPI
  ↓
Frontend
```

Esto mejoró la experiencia de usuario y preparó la API para una interfaz más moderna y reactiva.

### Milestone 7 — Frontend básico

Se construyó una pequeña interfaz de chat para poder probar la API de forma visual, desde un navegador, sin necesidad de usar Swagger únicamente.

Incluía:

- listado de conversaciones
- creación de nuevas conversaciones
- envío de mensajes
- recepción de respuestas
- manejo básico del estado del chat

### Milestone 8 — Docker Compose

Se montó la aplicación con una configuración local utilizando Docker Compose:

- PostgreSQL en un contenedor
- backend en FastAPI
- frontend en Vite
- entorno compartido con variables de entorno

Esto permitió ejecutar el proyecto completo de forma reproducible y simplificó el onboarding del equipo.

---

## Milestone 9 — Web Search (completado)

Se añadieron tool_calls (web_search) con DDGS para que el modelo pueda consultar en internet, tanto en mensajes normales como en streaming.

---

## Milestone 10 — CI/CD (completado)

Se han creado workflow para validar los cambios y publicar las imagenes de forma autmática.
También se ha añadido el release drafter para poder generar las release-notes a partir de los commits/prs automaticamente.

---

## Milestone 11 — Securización backend (completado)

### Objetivo

Antes de publicar la aplicación en internet hay que securizarla y implementar mecanismos de control para protegerla de usos indebidos.

### Tareas realizadas

- [x] Implementar autenticación y autorización con Github.
- [x] Proteger endpoints de la aplicación con la autorización.
- [x] Añadir soporte para cabeceras de proxy de confianza (`--proxy-headers` y `FORWARDED_ALLOW_IPS`).
- [x] Cookies y protección CSRF.
- [x] Implementar CORS para mi frontend.
- [X] Mover todos los secretos fuera del código.
- [x] Añadir logs sin información sensible ([guía y checklist](backend-logging.md)).

--- 

## Milestone 12 — Mejoras frontend (completado)

### Objetivo

Alinear el frontend con los cambios de securización del backend y otras correcciones importantes.

### Tareas realizadas

- [x] Añadir login, logout y gestión de sesión
- [x] Renderizado de markdown de los mensajes (`react-markdown` + `remark-gfm`, sin HTML crudo)
- [x] Corregir funcionalidad de generar titulo
- [x] Unificar estilos: tokens de diseño en `src/index.css` (colores, superficies, bordes) y clases comunes (`btn-primary`, `btn-icon`, `input`)
- [x] HTTPS, cookies, CORS y CSRF
- [x] Sustituir URLs `localhost` de API/SSE por configuración de producción y enviar credenciales en streaming.
- [x] Eliminar secretos y quitar persistencia del navegador si hay.
- [x] CSP, auditoria de dependencias (`npm audit --audit-level=high` en la CI)
- [x] Configuración de producción (nginx, ver `docs/frontend-production.md`)

### Mejoras de interfaz

- [x] Resaltado de sintaxis y botón "copiar" en los bloques de código
- [x] Mostrar los errores al usuario (avisos en pantalla) en lugar de solo en la consola
- [x] Campo de mensaje que crece automáticamente con el texto
- [x] Diseño responsive: barra lateral plegable en móvil
- [x] Modo oscuro (sigue el tema del sistema; basta con redefinir los tokens de diseño)
- [x] Revisión de accesibilidad: foco visible, etiquetas `aria` y contraste

---

## Milestone 13 — Azure (completado el 30/12/2026)

### Objetivo

Desplegar la aplicación de forma accesible desde Internet y preparar la infraestructura base para un entorno real.

### Tareas realizadas

- [x] Crear resource group
- [x] Elegir servicio de ejecución para la aplicación (Container Apps, ver [infraestructura](azure-infrastructure.md))
- [x] Definir la infraestructura en Bicep (`infra/`)
- [x] Forzar HTTPS en Azure y configurar TLS/certificado en el servicio de entrada.
- [x] Configurar variables de producción: URLs HTTPS y `AUTH_COOKIE_SECURE=true`.
- [x] Configurar y verificar las IPs de proxy de confianza (`FORWARDED_ALLOW_IPS`) para el servicio Azure elegido.
- [x] Definir `TRUSTED_PROXY_CIDR` en nginx con la red del ingress, y no exponer el backend a internet.
- [x] Elegir un LLM accesible desde Azure: OpenRouter, con modelos gratuitos (`openrouter/free`). El tope de gasto se fija en la propia clave.
- [x] Desplegar backend en Azure
- [x] Configurar variables y secretos
- [x] Configurar base de datos gestionada
- [x] Implementar TLS con validación de certificado para PostgreSQL (`DB_SSL_VERIFY=true`).
- [x] Activar y verificar TLS con validación de certificado para la conexión a PostgreSQL gestionado.
- [x] Desactivar el SQL echo en producción para evitar registrar consultas o datos sensibles.
- [x] Configurar Azure Monitor: logs en Log Analytics con 30 días de retención, alertas por
  correo y presupuesto mensual
- [x] Comprobar en producción el login, el chat y la búsqueda web
- [x] Conectar CI/CD con Azure: cada merge en `master` se despliega solo, sin contraseñas (OIDC)

### Resultado

La aplicación está publicada en Azure Container Apps con PostgreSQL gestionado. Decisiones, costes y comandos en [infraestructura en Azure](azure-infrastructure.md).

---

## Milestone 14 — Límites de uso y protección contra abuso (completado)

### Objetivo

Limitar el uso de la API y del LLM para evitar abusos y gastos inesperados.

### Tareas realizadas

- [x] Implementar rate limiting para proteger la API y sus endpoints públicos (por IP, en nginx).
- [x] Definir e implementar límites de uso para el chat/LLM y el web_search ([guía](usage-limits.md)).

---

## Definition of Done — Proyecto MVP (cumplida)

- [x] FastAPI funcionando correctamente
- [x] `GET /health` operativo
- [x] `POST /api/chat` funcionando
- [x] LLM local o remoto integrado
- [x] Conversaciones persistentes
- [x] PostgreSQL configurado y operativo
- [x] Streaming implementado
- [x] Web Search funcionando
- [x] Tests básicos pasando
- [x] Docker Compose preparado
- [x] CI/CD básico activo
- [x] Aplicación desplegada en Azure

---

## Milestone 15 — Pendiente

Única lista de tareas por hacer del proyecto.

### Con fecha límite

- [ ] Antes de que termine la prueba gratuita de Azure: pasar a pago por uso o exportar las conversaciones. Si no, Azure desactiva la aplicación y la base de datos.

### Mejoras

- [ ] Usar en la aplicación un usuario de PostgreSQL con menos permisos que el administrador.
- [ ] Confirmar en producción que las respuestas largas no superan los 240 segundos que permite el ingress.

### Solo si hace falta

- [ ] Pasar a un modelo de pago si los gratuitos fallan o se quedan cortos.
- [ ] Cuotas por usuario, si se admite más de una cuenta.
- [ ] Revisar los 2 avisos moderados de `npm audit` en `@tailwindcss/typography` cuando haya corrección.

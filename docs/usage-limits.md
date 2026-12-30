# Límites de uso

Qué límites hay, dónde se aplican y cómo cambiarlos. Al superar una cuota o un límite de peticiones la respuesta es `429`, y el frontend muestra un aviso.

## Por IP (nginx)

Definidos en `frontend/nginx/default.conf.template`:

| Rutas | Límite | Ráfaga |
| --- | --- | --- |
| `/api/auth/github/*` (login, público) | 10 por minuto | 10 |
| Resto de `/api/` | 10 por segundo | 40 |

El cuerpo de cada petición está limitado a 256 KB (`413`).

- **Detrás de un ingress** hay que definir `TRUSTED_PROXY_CIDR` en el contenedor de nginx con la red del ingress. Si no, nginx ve a todos los visitantes con la misma IP y comparten el límite.
- **El backend no limita por IP**: no debe ser accesible desde internet sin pasar por nginx.

## Por uso (backend)

Variables de entorno, con sus valores por defecto:

| Variable | Defecto | Qué limita |
| --- | --- | --- |
| `LLM_MAX_REQUESTS_PER_MINUTE` | 10 | Respuestas del LLM por minuto |
| `LLM_MAX_REQUESTS_PER_DAY` | 200 | Respuestas del LLM en 24 horas |
| `LLM_MAX_CONCURRENT_REQUESTS` | 2 | Generaciones simultáneas (respuestas y títulos) |
| `WEB_SEARCH_MAX_PER_MINUTE` | 20 | Búsquedas web por minuto |
| `WEB_SEARCH_MAX_PER_DAY` | 200 | Búsquedas web en 24 horas |
| `LLM_TIMEOUT_SECONDS` | 120 | Espera máxima sin recibir datos del LLM (con 1 reintento) |
| `LLM_MAX_OUTPUT_TOKENS` | 8192 | Tokens por llamada al LLM (incluye el razonamiento del modelo) |
| `LLM_MAX_TOKENS_PARAM` | `max_tokens` | Parámetro con el que se envía el tope anterior; `max_completion_tokens` para modelos de razonamiento de OpenAI/Azure |
| `LLM_MAX_HISTORY_CHARS` | 60000 | Historial enviado al LLM; se descartan los mensajes más antiguos |

- Los títulos automáticos tienen su propia cuenta, con los mismos límites que las respuestas.
- Una respuesta con búsquedas hace varias llamadas al LLM (hasta `LLM_MAX_TOOL_CALLS + 1`), pero cuenta como una.
- Sin cuota de búsqueda, la respuesta no falla: el modelo contesta sin buscar.
- Los usos se guardan en la tabla `usage_events`, así que un reinicio no pone las cuotas a cero. Los de más de 24 horas se borran solos.
- El máximo de generaciones simultáneas es **por proceso**: con varias réplicas se multiplica.
- Las cuotas son globales, no por usuario, porque la aplicación solo admite una cuenta.

Tamaños fijos en el código: 20.000 caracteres por mensaje (`MAX_MESSAGE_LENGTH`, en el backend y en `src/config.ts`) y 100 por título.

Estos límites no sustituyen a un tope de gasto en el proveedor del LLM ni a las alertas de presupuesto de Azure.

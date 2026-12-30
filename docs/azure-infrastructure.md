# Infraestructura en Azure

`infra/main.bicep` define todos los recursos y `infra/main.bicepparam` lee sus valores de variables de entorno. Compilar estos ficheros no crea nada en Azure; solo lo hace el comando de despliegue.

```text
Internet ─HTTPS─> ingress ─> [ nginx :8080 ─localhost─> FastAPI :8000 ] ─TLS─> PostgreSQL
                               una Container App, una réplica         └─HTTPS─> LLM externo
```

| Recurso | Configuración | Coste aproximado (Spain Central, sin servicios gratuitos) |
| --- | --- | --- |
| Container App | 0,5 vCPU y 1 GiB en total, de 0 a 1 réplicas | 0 € dentro de la cuota gratuita (unas 100 h activas al mes) |
| PostgreSQL Flexible Server 16 | B1ms, 32 GB, copias de 7 días | 17 €/mes |
| Log Analytics | 30 días, tope de 0,15 GB al día | 0 € dentro de la cuota gratuita |

## Decisiones

- **nginx y backend en la misma Container App.** Se hablan por `localhost`, así que el backend no tiene ninguna dirección propia y `FORWARDED_ALLOW_IPS` es `127.0.0.1`. Con dos apps, el ingress interno enruta por la cabecera `Host`, que nginx conserva con el dominio público.
- **Una réplica como máximo.** El tope de peticiones simultáneas y los límites de nginx son por proceso, y las migraciones se ejecutan al arrancar.
- **Se apaga sin tráfico.** La primera visita tras un rato de inactividad espera a que arranque. PostgreSQL sigue encendido.
- **Sin red privada para PostgreSQL.** Una red virtual propia obliga a pagar un balanceador y dos IPs públicas (unos 23 €/mes). A cambio, el firewall admite conexiones desde cualquier servicio de Azure, también de otros clientes. Lo protegen TLS con validación del certificado y una contraseña larga y aleatoria. Pasar a red privada más adelante obliga a recrear el entorno de Container Apps, cambia la URL y requiere migrar los datos.
- **Secretos en Container Apps**, no en Key Vault: menos piezas para un proyecto de una persona.
- **El backend usa el usuario administrador de PostgreSQL.** Pendiente de mejorar: un usuario con permisos solo sobre su base de datos.
- **Imágenes con el SHA del commit.** La CI las publica en GHCR (públicas) al mergear en `master`. Con `latest`, Azure no detectaría una versión nueva.

## Variables

| Variable | Secreta | Valor |
| --- | --- | --- |
| `IMAGE_TAG` | | SHA completo de un commit de `master` con la CI terminada |
| `DB_ADMIN_PASSWORD` | Sí | Al menos 24 caracteres aleatorios, con mayúsculas, minúsculas y números |
| `LLM_BASE_URL`, `LLM_MODEL` | | Endpoint compatible con OpenAI y modelo |
| `LLM_MAX_TOKENS_PARAM` | | Opcional, ver [límites de uso](usage-limits.md) |
| `LLM_API_KEY` | Sí | Clave del proveedor |
| `OAUTH_CLIENT_ID` | | OAuth App de GitHub para producción |
| `OAUTH_CLIENT_SECRET` | Sí | Secreto de esa OAuth App |
| `OAUTH_AUTHORIZED_USER_ID` | | ID numérico de la cuenta autorizada |

Las URLs (`FRONTEND_URL`, `CORS_ORIGINS`, `GITHUB_CALLBACK_URL`) las calcula la plantilla a partir del dominio que asigna Azure.

## Validar sin tocar Azure

```powershell
az bicep lint --file infra/main.bicep
```

## Desplegar

La primera vez hay que crear el resource group (`az group create --name ai-chat-rg --location spaincentral`) y una OAuth App de GitHub con URLs provisionales. **El despliegue crea recursos que consumen crédito:**

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File infra/deploy.ps1
```

- Pide la clave del LLM y las credenciales de la OAuth App, sin guardarlas, y usa la última imagen de `master`.
- Genera una contraseña de PostgreSQL nueva en cada despliegue y la actualiza a la vez en la aplicación.
- Toma `GITHUB_AUTHORIZED_USER_ID` de `backend/.env`.
- `-SoloValidar` comprueba la plantilla contra Azure sin crear nada.

Al terminar, copiar `url` y `callbackGitHub` en la OAuth App.

Para cambiar solo el modelo, sin volver a introducir los secretos (el siguiente despliegue con el script usará su valor de `-LlmModel`):

```powershell
az containerapp update --resource-group ai-chat-rg --name ai-chat --container-name backend --set-env-vars LLM_MODEL=<modelo>
```

## Despliegue automático

Cada merge en `master` despliega solo: el job `deploy` de la CI ejecuta `infra/update_images.py` cuando los tests, Bicep y las imágenes han terminado bien.

- Cambia **solo las imágenes**. Los cambios en `infra/*.bicep`, variables o secretos se siguen aplicando a mano.
- Espera a que la versión nueva esté sana y comprueba la web y la API. Si no arranca, Azure mantiene la anterior y el job falla.
- **Entra en Azure sin contraseñas (OIDC)**, con la identidad `ai-chat-github`, que solo acepta la rama `master` de este repositorio y solo puede gestionar la Container App. Ese permiso incluye leer los secretos de la aplicación, así que quien pueda escribir en `master` puede llegar a ellos.
- Las migraciones se ejecutan al arrancar y no se deshacen al volver atrás: deben ser compatibles con la versión anterior.

Para volver a una versión anterior: `python infra/update_images.py <sha>`.

La identidad y las alertas están en `infra/operations.bicep`, que no necesita secretos:

```powershell
az deployment group create --resource-group ai-chat-rg --template-file infra/operations.bicep --parameters alertEmail=<correo>
```

Los identificadores que usa GitHub (`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`) son variables del repositorio, no secretos. Si se recrea la identidad, hay que actualizar `AZURE_CLIENT_ID`. Si el repositorio cambia de dueño o se recrea, hay que actualizar `githubSubject`.

## Alertas

Llegan por correo y avisan también cuando se resuelven. Cuestan unos 0,50 €/mes, casi todo por la búsqueda en los logs.

| Alerta | Salta cuando |
| --- | --- |
| `ai-chat-errores-5xx` | Más de 5 respuestas 5xx en 15 minutos |
| `ai-chat-reinicios` | Un contenedor se reinicia más de 2 veces |
| `ai-chat-bd-caida` | PostgreSQL no responde |
| `ai-chat-bd-disco` | El disco de PostgreSQL supera el 80 % |
| `ai-chat-errores-log` | Más de 5 errores del backend en 15 minutos. Cubre los fallos del LLM, que en streaming devuelven estado 200 |

No hay comprobación periódica de disponibilidad: cada visita encendería la aplicación, que se apaga sin tráfico.

## Si falla el LLM

El evento `llm.request.failed` de los logs lleva el código HTTP del proveedor: 401 (clave), 402 (sin saldo), 404 (modelo no disponible), 429 (límite o modelo saturado). En Log Analytics:

```kusto
ContainerAppConsoleLogs_CL
| where ContainerName_s == "backend" and Log_s has "llm.request.failed"
| sort by TimeGenerated desc
```

## Comprobar en el primer despliegue

- [x] `TRUSTED_PROXY_CIDR`: el access log de nginx muestra la IP del visitante. Si muestra una `100.x`, o todas las peticiones comparten IP, ajustar `trustedProxyCidr`. Mientras no coincida, todos los visitantes comparten el límite por IP.
- [x] La conexión con PostgreSQL funciona con `DB_SSL_VERIFY=true`.
- [ ] Las respuestas largas no superan los 240 segundos que permite el ingress.
- [ ] El resto de la [lista de verificación](azure-deployment-context.md#deployment-verification-checklist).

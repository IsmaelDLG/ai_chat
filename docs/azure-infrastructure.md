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

Con las variables definidas en la terminal. **Crea recursos que consumen crédito:**

```powershell
az group create --name ai-chat-rg --location spaincentral
```

```powershell
az deployment group what-if --resource-group ai-chat-rg --parameters infra/main.bicepparam
```

```powershell
az deployment group create --resource-group ai-chat-rg --parameters infra/main.bicepparam
```

El segundo comando solo muestra los cambios previstos. Al terminar el tercero, registrar el valor de salida `githubCallbackUrl` en la OAuth App de GitHub.

## Comprobar en el primer despliegue

- [ ] `TRUSTED_PROXY_CIDR`: el access log de nginx muestra la IP del visitante. Si muestra una `100.x`, o todas las peticiones comparten IP, ajustar `trustedProxyCidr`. Mientras no coincida, todos los visitantes comparten el límite por IP.
- [ ] La conexión con PostgreSQL funciona con `DB_SSL_VERIFY=true`.
- [ ] Las respuestas largas no superan los 240 segundos que permite el ingress.
- [ ] El resto de la [lista de verificación](azure-deployment-context.md#deployment-verification-checklist).

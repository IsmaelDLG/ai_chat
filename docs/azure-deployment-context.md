# HTTPS and Azure deployment context

This guide records the current HTTPS-related implementation, the deployment settings it
expects, and the work still required before exposing the project on Azure. The chosen
design is in [azure-infrastructure.md](azure-infrastructure.md), which takes precedence
over the options discussed here. It is an
assessment and checklist, not evidence that the application is already production-ready.

## Recommended deployment shape

For a small portfolio project, keep TLS termination and HTTP-to-HTTPS enforcement at an
Azure-managed ingress. A reasonable starting architecture is:

- A production-built frontend served by a static hosting service or production web server.
- The FastAPI container behind an Azure HTTPS ingress.
- Azure Database for PostgreSQL, reachable only from the backend network.
- Azure Key Vault (or the selected hosting service's secret integration) for credentials.

Azure Container Apps is a possible backend host; App Service for Containers is another.
The repository does not yet select one. The ingress, network path, and trusted proxy
addresses differ by service, so choose the host before setting `FORWARDED_ALLOW_IPS`.
Do not assume the development Compose file is a production deployment.

Where possible, serve the frontend and API under the same origin (for example, route
`/api` to the backend). If using separate hosts, use a custom domain arrangement under
the same site, such as `app.example.com` and `api.example.com`, to avoid third-party
cookie restrictions.

## Current HTTPS and authentication behavior

- The backend Docker image starts Uvicorn with `--proxy-headers`. Uvicorn uses
  `FORWARDED_ALLOW_IPS` to decide which connecting proxies it trusts. The production
  Compose override requires this value; it cannot determine Azure's trusted proxy
  addresses for you.
- Uvicorn's proxy middleware uses trusted forwarded scheme/client-address headers. The
  backend currently builds OAuth and frontend redirects from configured URLs rather than
  the request host or scheme.
- The auth routes set `HttpOnly` cookies. `AUTH_COOKIE_SECURE=true` makes OAuth and
  session cookies Secure. The production Compose override sets it explicitly.
- The default `AUTH_COOKIE_SAMESITE` is `lax`. `none` is permitted only with Secure
  cookies. If frontend and API are on different sites, cross-site cookies may require
  `SameSite=None; Secure`; browsers can still restrict third-party cookies.
- CORS allows credentials and uses the configured `CORS_ORIGINS`. Unsafe cookie-auth
  requests are checked against configured origins (and the OAuth callback origin).
- GitHub OAuth callback and post-login frontend redirect are configured separately by
  `GITHUB_CALLBACK_URL` and `FRONTEND_URL`. The callback must exactly match the GitHub
  OAuth App configuration.
- `/docs` and OpenAPI are only served when `ENVIRONMENT=development`. The public `/health`
  endpoint is not an authentication boundary. `/health` currently returns a simple status and does not check database
  readiness.

Relevant implementation: [production Compose override](../compose.production.yaml),
[backend startup](../backend/Dockerfile), [settings](../backend/app/core/config.py),
[auth routes](../backend/app/api/routes/auth.py), and
[CSRF/origin checks](../backend/app/api/auth_deps.py).

## Deployment blockers and required changes

### 1. Frontend API URLs and streaming credentials

The frontend currently hardcodes `http://localhost:8000` in its
[Axios client](../frontend/src/api/client.ts) and its
[streaming request](../frontend/src/api/messages.ts). An HTTPS site calling those URLs
will fail in a browser (localhost points to the user's computer, and HTTP API calls from
an HTTPS page are mixed content).

Before deploying, make the API base URL configurable or use a same-origin `/api` route.
Build the streaming URL from that same base. For a cross-origin API, the streaming `fetch`
must send credentials (`credentials: "include"`); Axios already has `withCredentials:
true`. Do not deploy the Vite development server as the production frontend.

### 2. PostgreSQL transport and logging

The [database engine setup](../backend/app/dataaccess/db.py) and Alembic share the same
URL and TLS settings, and SQL echo is off. With `DB_SSL_VERIFY=true` the connection
requires TLS and validates the server certificate and hostname against the system CAs;
the default (`false`) is for the local Compose database. Before connecting to Azure
Database for PostgreSQL:

- Set `DB_SSL_VERIFY=true` and verify the connection.
- Use private networking/firewall rules so only the backend can reach the database.
- Keep SQL echo disabled; query logs may expose sensitive values or user data.
- Store production data in the managed database, not the Compose PostgreSQL container.
- Configure backups, retention, recovery access, and least-privilege database credentials.

The local [Compose file](../compose.yaml) publishes PostgreSQL on port 5432 and uses a
bind-mounted backend source tree. Do not expose the database port or use those development
mounts in the Azure deployment.

### 3. Azure ingress and forwarded-header trust

Configure the selected Azure service to:

1. Attach the production hostname and a managed or correctly provisioned TLS certificate.
2. Enforce HTTPS at the public ingress (HTTPS-only or equivalent); redirect or reject
   plain HTTP before it reaches the application.
3. Forward the original scheme to the backend.
4. Ensure the backend is reachable only through the intended ingress/network path.
5. Set `FORWARDED_ALLOW_IPS` to the actual trusted proxy peer addresses supported by that
   service. Confirm the service's behavior for client-supplied forwarded headers; do not
   trust arbitrary senders or use `*` unless the backend is network-isolated and the
   ingress safely overwrites those headers.

The Azure service has not yet been selected, so the proxy allowlist and exact ingress
configuration remain unresolved. Do not copy a guessed or local value into production.
The application does not implement its own HTTPS redirect; Azure is responsible for
public HTTPS enforcement.

### 4. Production frontend/API origin and cookies

Set exact production origins; do not use wildcard origins with cookie credentials.
Prefer one origin or same-site custom domains. If the frontend and API are on different
sites, evaluate `AUTH_COOKIE_SAMESITE=none` together with `AUTH_COOKIE_SECURE=true` and
test in supported browsers; third-party cookie restrictions may still interfere.

The production override requires these URL values to be present but does not validate
that they use HTTPS. Check them before deployment:

- `GITHUB_CALLBACK_URL`: `https://<api-host>/api/auth/github/callback`
- `FRONTEND_URL`: `https://<frontend-host>`
- `CORS_ORIGINS`: the exact frontend origin, with no path (for example,
  `https://<frontend-host>`)

Register the exact HTTPS callback URL in the GitHub OAuth App. Configure the GitHub
client ID, client secret, and allowlisted numeric GitHub user ID in Azure settings.

## Required production configuration

The backend reads these values from environment variables. Keep them out of source
control, Docker build arguments, image layers, and logs. Supply secrets through the
selected Azure service's secret integration or Key Vault; the application currently
expects environment variables. The checked-in `backend/.env.example` contains local
development values; do not use it unchanged for Azure or upload a real `backend/.env`.

| Variable | Production requirement |
| --- | --- |
| `ENVIRONMENT` | `production` |
| `AUTH_COOKIE_SECURE` | `true` |
| `AUTH_COOKIE_SAMESITE` | `lax` for same-site deployment; consider `none` only for cross-site cookies |
| `GITHUB_CLIENT_ID` | GitHub OAuth App client ID |
| `GITHUB_CLIENT_SECRET` | Store as a secret |
| `GITHUB_CALLBACK_URL` | Exact public HTTPS callback registered with GitHub |
| `GITHUB_AUTHORIZED_USER_ID` | Numeric GitHub ID permitted to use the API |
| `FRONTEND_URL` | Public HTTPS frontend URL used after login |
| `CORS_ORIGINS` | Comma-separated exact HTTPS frontend origins |
| `FORWARDED_ALLOW_IPS` | Verified trusted ingress/proxy peer addresses for the chosen Azure service |
| `DB_USER`, `DB_PASSWORD` | Least-privilege managed PostgreSQL credentials; password is a secret |
| `DB_HOST`, `DB_NAME` | Managed PostgreSQL hostname (and port if required) and database name |
| `DB_SSL_VERIFY` | `true` |
| `LLM_MAX_TOKENS_PARAM` | `max_completion_tokens` if the model rejects `max_tokens` (OpenAI/Azure reasoning models) |
| `LLM_BASE_URL`, `LLM_MODEL` | Reachable production model endpoint and model name |
| `LLM_API_KEY` | Store as a secret when the model endpoint requires it |
| `AUTH_SESSION_COOKIE_NAME`, `AUTH_SESSION_MAX_AGE_SECONDS` | Optional; retain secure defaults unless there is a reason to change them |

`compose.production.yaml` is a local Compose override for the backend's production
environment values. It is not an Azure deployment manifest, does not provision TLS, and
does not convert the frontend to a production build. The current CI builds and publishes
container images to GHCR; it does not deploy them to Azure. Use a reviewed deployment
workflow and immutable image tags/digests rather than relying on `latest`. The local
Compose invocation is documented in the [README](../README.md).

## Public-deployment security work still outstanding

HTTPS protects transport but does not replace application controls. Rate limits
and usage quotas are implemented (see [usage limits](usage-limits.md)); they rely on nginx
being the only public entry point and on `TRUSTED_PROXY_CIDR` matching the ingress.
Before opening the API to public traffic:

- Set `TRUSTED_PROXY_CIDR`, keep the backend on internal ingress, and set a spending cap
  at the LLM provider.
- Keep authorization enabled and verify the configured GitHub allowlist. This project
  currently targets a single allowlisted GitHub user, not general public registration.
- Review logs and monitoring. Disable SQL echo, avoid logging cookies/tokens/secrets or
  message content, and configure alerts and Azure spending budgets.
- Run Alembic migrations as a controlled deployment step when scaling beyond one
  backend replica; the current container runs migrations on startup.
- Configure health/readiness probes deliberately. `/health` is a basic liveness response,
  not a database readiness check.
- Restrict administrative endpoints and database access; keep only required ingress
  public.

## Deployment verification checklist

- [ ] Azure HTTPS-only is enabled; HTTP does not serve the application.
- [ ] The public certificate is valid for the deployed hostname.
- [ ] Frontend assets contain no `localhost` API URLs and no browser mixed-content errors.
- [ ] OAuth login uses the exact registered HTTPS callback and returns to the HTTPS frontend.
- [ ] Login response cookies include `Secure`, `HttpOnly`, and the intended `SameSite`
  policy; logout clears the same cookie attributes.
- [ ] Cross-origin API requests, if used, send credentials and receive CORS responses only
  for the configured frontend origin.
- [ ] A request with an untrusted `Origin` is rejected for unsafe methods.
- [ ] Forwarded scheme headers are honored only from the verified Azure ingress path.
- [ ] Database connections use TLS with certificate validation, and the database is not
  publicly exposed.
- [ ] A non-allowlisted GitHub account cannot use protected API endpoints.
- [ ] Rate limits, usage limits, monitoring, backups, and budget alerts are in place.
- [ ] Logs and image/config inspection reveal no secrets or sensitive SQL/data.

## Decisions to make before service-specific instructions

- Azure hosting service and ingress/network topology.
- Frontend hosting and whether frontend/API share an origin or site.
- Custom domain names, DNS ownership, and certificate ownership.
- Trusted proxy addresses and forwarded-header behavior for the selected Azure service.
- Managed PostgreSQL network access and TLS certificate-verification implementation.
- Secret delivery method (Key Vault references or application-managed identity integration).
- Rate-limiting and usage-cap strategy, plus the Azure deployment workflow.

# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Monorepo for a single-user AI chat app: FastAPI + async SQLAlchemy/PostgreSQL backend (`backend/`), React 19 + Vite + Zustand + Tailwind frontend (`frontend/`), talking to an OpenAI-compatible LLM endpoint (typically Ollama). Docs and roadmap in `docs/` (roadmap is in Spanish; many code comments are too).

## Commands

Full stack (from repo root; requires `backend/.env`, see `backend/.env.example`):

```powershell
docker compose --env-file backend/.env up --build
# production-ish override (secure cookies, nginx on :8080); port-8080 URLs live in
# backend/.env.production.local (git-ignored, copy of backend/.env.production.example):
docker compose --env-file backend/.env --env-file backend/.env.production.local -f compose.yaml -f compose.production.yaml up --build
```

The backend container runs `alembic upgrade head` before starting uvicorn.

Backend (run from `backend/`; `Settings` loads `.env` from the CWD and requires `LLM_MODEL` and `DB_*` vars to be set even for tests):

```powershell
pip install -r requirements.txt
uvicorn app.main:app --reload
black --check .          # CI enforces black formatting
black .
pytest                   # all tests
pytest tests/api/test_messages.py::test_create_message_persists_without_generating_response
alembic revision --autogenerate -m "description"
alembic upgrade head
```

Frontend (run from `frontend/`):

```powershell
npm ci
npm run dev       # http://localhost:5173
npm run lint
npm run build     # tsc -b && vite build — CI runs lint + build
```

CI (`.github/workflows/ci.yaml`): backend black + pytest on Python 3.12, frontend `npm audit --audit-level=high` + lint + build on Node 22, then Docker image builds (pushed to GHCR on master only).

`frontend/Dockerfile` is multi-stage: `dev` (Vite, used by `compose.yaml`), `build` (`VITE_API_BASE_URL` build arg, default `/api`) and `production` (last stage, so the CI image; unprivileged nginx on port 8080). `compose.production.yaml` switches the frontend to `production`, exposed on http://localhost:8080. nginx config is `frontend/nginx/default.conf.template` (SPA fallback, caching, unbuffered `/api/` proxy to `API_UPSTREAM` for NDJSON streaming, CSP and security headers); see `docs/frontend-production.md`. Keep the CSP strict: no inline scripts/styles.

## Backend architecture

Strict layering, wired with FastAPI `Depends` in `app/api/deps.py`:

`api/routes/*` → `services/*` → `dataaccess/repositories/*` → `dataaccess/models/*` (ORM)

- **Two kinds of "models"**: `app/dataaccess/models/` are SQLAlchemy ORM tables (`Conversations`, `Messages`, `AuthSession`); `app/models/` are Pydantic DTOs. Repositories accept/return DTOs, so services never touch ORM objects.
- **New ORM models** must be imported in `app/dataaccess/models/__init__.py` so Alembic autogenerate (`alembic/env.py`) sees them.
- **Errors**: services raise domain exceptions from `app/core/exceptions.py`; `app/main.py` registers handlers mapping them to HTTP status codes (e.g. `LLMNotAvailableError` → 503). Adding a new domain exception means adding a handler there.
- **Config**: `app/core/config.py` `get_settings()` (lru-cached pydantic-settings). Several modules (`db.py`, `llm/client.py`, `utils/web_search.py`) read settings at import time.

### Message / LLM flow

Sending a message is two calls: `POST /api/conversations/{id}/messages` persists the user message; then `POST /api/messages/{message_id}/response` (blocking) or `.../response/sse` (streaming) generates the assistant reply from the full conversation history.

- `app/integrations/llm/chat.py` runs a tool-calling loop (up to `LLM_MAX_TOOL_CALLS` rounds) with a single `web_search` tool (`integrations/llm/tools.py` → `utils/web_search.py`, DuckDuckGo via `ddgs`). Any failure is wrapped as `LLMNotAvailableError`.
- The "sse" endpoint actually streams **NDJSON** (`application/x-ndjson`): each line is a `MessageDTO` with `id: null` and a content delta, and the final line is the persisted assistant message with its real ID. The frontend (`src/api/messages.ts`) parses this line-by-line with `fetch` rather than axios.

### Auth

GitHub OAuth with a DB-backed session in an HttpOnly cookie (`api/routes/auth.py`, `services/auth.py`, `api/auth_deps.py`).

- Conversation/message routers use `dependencies=[Depends(require_authorized_user)]`, which checks the session, validates the `Origin`/`Referer` against `CORS_ORIGINS` + the OAuth callback origin for unsafe methods (CSRF), and allowlists a single numeric `GITHUB_AUTHORIZED_USER_ID`.
- The OAuth callback only creates a session for that ID; other accounts are redirected to `FRONTEND_URL/?auth_error=unauthorized`.
- Public routes: `/health`, OAuth login/callback, and (only with `ENVIRONMENT=development`) `/docs` and `/openapi.json`. `/docs` is a custom Swagger page in `main.py` that injects a "Sign in with GitHub" button (`/api/auth/github/login?return_to=swagger`).

### Usage limits

See `docs/usage-limits.md`. Every endpoint that calls the LLM must declare `dependencies=[Depends(limit_llm_usage(UsageKind...))]` (`api/deps.py`): it enforces DB-backed quotas (`usage_events`, `services/usage.py`) and a per-process concurrency cap, raising `UsageLimitExceededError` → 429 with `Retry-After`. Services call `release_connection()` before awaiting the LLM so slow responses don't hold DB connections. Per-IP limits live in nginx, so the backend must not be publicly reachable.

### Azure

`infra/main.bicep` defines the Azure resources (Container Apps + PostgreSQL Flexible Server); see `docs/azure-infrastructure.md`. nginx and the backend are two containers of the same Container App and talk over localhost. New backend settings needed in production must be added there. Validate with `az bicep lint --file infra/main.bicep`. Pushes to master auto-deploy the new images (CI `deploy` job → `infra/update_images.py`, OIDC); Bicep and settings changes are applied manually. Migrations run on startup, so keep them backward compatible. Deploy identity and alerts are in `infra/operations.bicep`.

### Logging

Structured JSON logs to stdout (`app/core/logging.py`); a middleware in `main.py` attaches a request ID (`X-Request-ID`) and logs route templates. Follow `docs/backend-logging.md`: log via `extra={"event_name": ..., "request_id": ...}`, and never log prompts/responses, cookies, tokens, OAuth params, SQL params, or query strings.

## Testing patterns

- API tests use `TestClient(app)` and override dependencies via `monkeypatch.setitem(app.dependency_overrides, ...)` — typically replacing the service with a `MagicMock`/`AsyncMock` and `require_authorized_user` with `lambda: None`.
- Repository tests use an in-memory `sqlite+aiosqlite` engine with `Base.metadata.create_all` — no Postgres needed. Keep ORM column types SQLite-compatible.
- Tests must not depend on a running LLM or real secrets (CI uses dummy env values).

## Frontend

- `src/api/` holds axios calls (`client.ts`, base URL from `src/config.ts`: `VITE_API_BASE_URL`, default `/api`, proxied to the backend by Vite in dev via `VITE_PROXY_TARGET`; `withCredentials: true`; 401/403 trigger a session re-check in `state/authStore.ts`) plus adapters converting snake_case API responses into camelCase types in `src/types/`.
- State lives in Zustand stores in `src/state/` (`conversationsStore`, `messagesStore`); components under `src/components/{Chat,Sidebar}` read from those stores.
- Styling: Tailwind v4 design tokens in `src/index.css` (`@theme`: `primary`, `accent` (brand color for text/icons), `surface`, `surface-muted`, `border`, `foreground`, `muted`, `code`, ...) plus shared classes `btn-primary`, `btn-icon`, `input`. Use these instead of raw palette colors (`gray-*`, `blue-*`). Dark mode follows `prefers-color-scheme` by redefining the tokens in `index.css`, so components need no `dark:` variants (exception: `dark:prose-invert`). Keep text contrast ≥ 4.5:1 in both themes.
- Assistant messages render markdown via `react-markdown` + `remark-gfm` + `rehype-highlight` inside `prose`; never enable raw HTML. Code blocks use `Chat/CodeBlock.tsx` (copy button) and the `.hljs-*` colors in `index.css`.
- User-facing errors: call `reportError(message, error)` from `state/toastStore.ts` (logs to console and shows a toast; skips 401/403, which `authStore` handles). UI-only state (mobile sidebar) lives in `state/uiStore.ts`.

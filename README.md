# AI Chat

[![CI](https://github.com/IsmaelDLG/ai_chat/actions/workflows/ci.yaml/badge.svg?branch=master)](https://github.com/IsmaelDLG/ai_chat/actions/workflows/ci.yaml)

A personal, single-user AI chat: a FastAPI backend and a React frontend that talk to any OpenAI-compatible LLM (Ollama locally, or a hosted provider). It runs with Docker Compose and deploys to Azure from GitHub Actions.

![Demo: starting a conversation, asking a question and watching the answer stream with highlighted code](docs/demo.gif)

## Features

- Persistent conversations with generated titles and streaming responses
- Web search the model can call when it needs current information
- Markdown, syntax highlighting, dark mode and a responsive layout
- GitHub login restricted to a single authorized account
- Per-IP rate limits and LLM usage quotas
- Infrastructure as code (Bicep), automatic deployment and email alerts

## Tech stack

| Part | Technologies |
| --- | --- |
| Backend | Python 3.12, FastAPI, async SQLAlchemy, Alembic, PostgreSQL 16 |
| Frontend | React 19, TypeScript, Vite, Zustand, Tailwind CSS 4 |
| Production | nginx, Azure Container Apps, Azure Database for PostgreSQL |
| CI/CD | GitHub Actions, GitHub Container Registry |

## Repository structure

```text
ai_chat/
├── backend/                  FastAPI app, Alembic migrations and tests
├── frontend/                 React app and production nginx config
├── infra/                    Azure resources (Bicep) and deploy scripts
├── docs/                     Guides and roadmap
├── .github/workflows/        CI/CD and release drafts
├── compose.yaml              Local development stack
└── compose.production.yaml   Local test of the production setup
```

## Getting started

### Prerequisites

- Docker with Docker Compose
- An OpenAI-compatible LLM endpoint, such as [Ollama](https://ollama.com), with a model that supports tool calling
- A GitHub account, to create the OAuth App used for login

### 1. Clone the repository

```bash
git clone https://github.com/IsmaelDLG/ai_chat.git
cd ai_chat
```

### 2. Create a GitHub OAuth App

[Register an OAuth App](https://github.com/settings/applications/new) with these URLs and generate a client secret:

- Homepage URL: `http://localhost:5173`
- Authorization callback URL: `http://localhost:8000/api/auth/github/callback`

### 3. Configure the environment

Copy the example file:

```powershell
Copy-Item backend/.env.example backend/.env
```

Then edit `backend/.env`. These are the values you need to review; the rest have working defaults:

| Variable | Value |
| --- | --- |
| `LLM_BASE_URL` | LLM endpoint. For Ollama on the same machine: `http://host.docker.internal:11434/v1/` (inside a container, `127.0.0.1` is the container itself) |
| `LLM_MODEL`, `LLM_API_KEY` | Model name and API key (any text for Ollama) |
| `DB_PASSWORD` | Password for the local database |
| `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` | From the OAuth App |
| `GITHUB_AUTHORIZED_USER_ID` | Numeric ID of the only account allowed to use the app: `gh api user --jq .id` |

`backend/.env` is ignored by git. Never commit it.

### 4. Run the project

```powershell
docker compose --env-file backend/.env up --build
```

| Service | URL |
| --- | --- |
| App | <http://localhost:5173> |
| API docs (Swagger, development only) | <http://localhost:8000/docs> |
| Health check | <http://localhost:8000/health> |

Database migrations run automatically when the backend starts.

To stop it, run `docker compose --env-file backend/.env down`. Adding `-v` also **deletes the database**.

## Development

Backend, from `backend/` and with its virtual environment active:

```powershell
pip install -r requirements.txt
black --check .
pytest
```

Frontend, from `frontend/`:

```powershell
npm ci
npm run lint
npm run build
```

Tests need neither PostgreSQL nor an LLM. The same checks run in CI on every pull request.

## Production

Every merge to `master` runs the CI, publishes the images and deploys them to Azure. nginx serves the frontend and is the only public entry point; it forwards `/api` to the backend.

- [Azure infrastructure](docs/azure-infrastructure.md): design, costs, first deployment, alerts and troubleshooting
- [Frontend in production](docs/frontend-production.md): nginx, security headers and how to test the production setup locally

## Security

- Conversation and message endpoints require a session from the authorized GitHub account. Only the health check and the GitHub login routes are public.
- Sessions are stored in the database and identified by an HttpOnly cookie. Unsafe requests are checked against the allowed origins (CSRF).
- Swagger and the OpenAPI schema are only served when `ENVIRONMENT=development`.
- See [usage limits](docs/usage-limits.md) and [backend logging](docs/backend-logging.md) for quotas and what must never be logged.

## Roadmap

The MVP is complete. Finished milestones and pending work are in the [roadmap](docs/roadmap.md) (in Spanish), and published versions in [releases](https://github.com/IsmaelDLG/ai_chat/releases).

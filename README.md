# AI Chat

## Introduction

AI Chat is a full-stack conversational application built as a monorepo with a Python backend and a TypeScript frontend. The project is designed to evolve from a simple MVP into a more complete AI application with persistent conversations, local LLM integration, streaming responses, Docker support, and future cloud-ready capabilities.

The backend is built with FastAPI and PostgreSQL, and it is designed to work with a local or remote LLM service such as Ollama. The frontend is a lightweight React + Vite interface for interacting with the chat API.

This repository is structured to keep the API, data layer, and UI separated while staying easy to run locally during early development.

---

## Repository Structure

```text
ai-chat/
├── backend/
│   ├── app/
│   ├── tests/
│   ├── alembic/
│   ├── .env
│   ├── Dockerfile
│   ├── requirements.txt
│   └── alembic.ini
├── frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   ├── vite.config.ts
│   └── Dockerfile
├── docs/
│   └── backend-roadmap.md
├── compose.yaml
├── README.md
└── .gitignore
```

### Main components

- `backend/`: FastAPI backend, business logic, repositories, database models, and tests.
- `frontend/`: Vite React application for the user interface.
- `docs/`: design notes, roadmap, and reference documents.
- `compose.yaml`: local development orchestration for PostgreSQL, backend, and frontend.

For the detailed project roadmap and Milestones, see [docs/backend-roadmap.md](docs/backend-roadmap.md).

---

## Installation Instructions

### Prerequisites

Before starting the project, make sure you have:

- Docker and Docker Compose installed
- Git available on your machine
- Access to a PostgreSQL instance and a compatible LLM backend such as Ollama
- A local environment file for the backend with the required variables

### 1. Clone the repository

```bash
git clone <repository-url>
cd ai_chat
```

### 2. Configure environment variables

Create a `backend/.env` file with the required values for the application and database. A typical example is:

```env
DB_USER=postgres
DB_PASSWORD=postgres
DB_NAME=ai_chat
LLM_BASE_URL=http://host.docker.internal:11434/v1
LLM_API_KEY=not-needed
LLM_MODEL=llama3
```

The exact values depend on your local environment and the LLM endpoint you are connecting to.

### 3. Run the project with Docker Compose

From the repository root:

```powershell
docker compose --env-file backend/.env up --build
```

This starts:

- `db`: PostgreSQL on port `5432`
- `backend`: FastAPI on `http://localhost:8000`
- `frontend`: Vite app on `http://localhost:5173`

The backend waits for PostgreSQL to become healthy and then runs migrations before starting the API.

For a production environment behind an HTTPS-terminating Azure ingress, configure the HTTPS
`GITHUB_CALLBACK_URL`, `FRONTEND_URL`, and `CORS_ORIGINS` in `backend/.env`, and set
`FORWARDED_ALLOW_IPS` to the trusted proxy IPs. Then apply the production Compose override:

```powershell
docker compose --env-file backend/.env -f compose.yaml -f compose.production.yaml up --build
```

The override sets `ENVIRONMENT=production` and `AUTH_COOKIE_SECURE=true`. Configure HTTPS-only
and the TLS certificate at Azure; Compose does not terminate HTTPS. This override also leaves the
frontend on Vite's development server, so it is for a backend-behind-Azure-ingress setup, not a
standalone production frontend stack. See the [Azure deployment context](docs/azure-deployment-context.md)
for current blockers and the security checklist.

### 4. Stop the application

```powershell
docker compose down
```

To remove the PostgreSQL data volume as well:

```powershell
docker compose down -v
```

---

## Usage Guide

### Backend API

Once the backend is running, you can access the interactive API docs here:

- Swagger UI: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

Swagger UI and the OpenAPI schema are only served when `ENVIRONMENT=development`; there they are public so endpoint documentation is visible. Use the **Sign in with GitHub** button in Swagger to log in and return to `/docs`; logins started at `/api/auth/github/login` without a return target still redirect to the frontend. Calling protected operations from Swagger requires a valid session and returns `401` if unauthenticated or `403` if the signed-in GitHub account is not allowlisted.

The application exposes conversation endpoints in the backend service and can be used to:

- create a new conversation
- retrieve existing conversations
- send a user message
- receive an AI response
- persist chat history in PostgreSQL

### GitHub authentication

The backend uses GitHub OAuth and an HttpOnly session cookie. Create a GitHub OAuth App and configure these values in `backend/.env`:

```env
GITHUB_CLIENT_ID=<OAuth app client ID>
GITHUB_CLIENT_SECRET=<OAuth app client secret>
GITHUB_CALLBACK_URL=http://localhost:8000/api/auth/github/callback
GITHUB_AUTHORIZED_USER_ID=<your GitHub numeric user ID>
```

Set the callback URL in the GitHub OAuth App to the exact same URL. With GitHub CLI installed and authenticated as your account, get the numeric ID with `gh api user --jq .id`; usernames are not used for authorization. Do not commit the client secret.

Start login by navigating to `http://localhost:8000/api/auth/github/login`. After GitHub redirects back, the backend creates a database-backed session and redirects to the configured frontend URL. `GET /api/auth/session` reports the signed-in GitHub identity and whether it is allowlisted. Accounts other than the configured one do not get a session: they are redirected to the frontend with `?auth_error=unauthorized`. `POST /api/auth/logout` revokes the current session.

All conversation and message endpoints require a valid session and return `403` for authenticated GitHub users other than the configured ID. `GET /health` remains public. OAuth login initiation and callback are the only unauthenticated bootstrap routes. Unsafe cookie-authenticated requests must originate from a configured frontend origin; same-origin requests from Swagger use the configured OAuth callback origin. Production deployments must use HTTPS and set `AUTH_COOKIE_SECURE=true`.

### Frontend

Open the frontend in the browser:

- `http://localhost:5173`

From there, the UI lets you start conversations, send prompts, and read responses from the backend in a simple chat interface.

### Local LLM integration

The backend is designed to connect to an LLM service such as Ollama running on a LAN host or another reachable machine. The URL and model are configured through environment variables in `backend/.env`.

---

## Appendix: Roadmap

The project follows a staged roadmap that starts with a basic backend and progressively adds more advanced AI and cloud capabilities.

The roadmap includes milestones for:

- FastAPI and health checks
- conversation and message persistence
- PostgreSQL and Alembic migrations
- local LLM integration via Ollama
- streaming responses
- frontend basics
- Docker Compose setup
- future web search, CI/CD, and Azure deployment work

The full roadmap is documented in [docs/roadmap.md](docs/roadmap.md).

---

> The repository is intentionally organized as a monorepo so the backend and frontend can evolve together while sharing the same project lifecycle.

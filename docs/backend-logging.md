# Backend logging guidance

## Goals

Use structured JSON application logs written to stdout/stderr. Let the Azure hosting
platform collect them into Azure Monitor/Application Insights; do not write persistent
log files inside the container. Use Python's `logging` API with a JSON formatter, and
keep metrics/traces separate from detailed log events where possible.

Each event should carry only useful operational context, such as:

- timestamp, severity, service, environment, and release/version
- a generated request/correlation ID (and trace ID when tracing is enabled)
- event name, route template, HTTP method, status code, and duration
- a safe outcome/reason category, not raw request or response data

Log request paths as route templates (for example, `/api/messages/{message_id}/response`)
and never include query strings. This avoids recording transient credentials and makes
logs easier to aggregate.

## Useful events

- Request completion: route template, method, status, duration, request ID.
- Authentication and authorization: success/failure category, CSRF rejection, and
  allowlist denial. Do not log cookie values, OAuth parameters, or access tokens.
- LLM and web-search calls: provider/model, duration, success/failure category, retry
  count, token counts, and estimated usage/cost. Do not log prompts or generated text.
- Database and migrations: connection failures, migration outcome, and slow-operation
  duration. Do not log SQL statements, bound parameters, credentials, or connection URLs.
- Unexpected exceptions: exception type and stack trace linked to the request ID, while
  keeping the HTTP response generic and excluding request bodies and secret values.

## Never log

- `Authorization`, `Cookie`, or `Set-Cookie` headers
- OAuth `code` or `state`, GitHub access tokens, session tokens, API keys, or passwords
- chat prompts/responses, raw request bodies, or unnecessary personal data
- database URLs, SQL parameters, or secret configuration values

Keep logs access-controlled with Azure RBAC, choose a retention period appropriate for
debugging and privacy requirements, and alert on sustained 5xx responses, unusual
authentication failures, dependency failures, and unexpected LLM/search usage.

## Current issues to address

- The [backend Dockerfile](../backend/Dockerfile) starts Uvicorn with access logging
  enabled by default. Its access log includes the request target and query string. The
  GitHub [OAuth callback](../backend/app/api/routes/auth.py) receives `code` and `state`
  in that query string. Disable the default access log or replace it with a redacted
  request logger that records only the route template and safe metadata.
- The [database engine](../backend/app/dataaccess/db.py) currently uses `echo=True`.
  Disable SQL echo in production to prevent SQL and parameter values appearing in logs.
- The generic exception handler in [main.py](../backend/app/main.py) returns a generic
  500 response but does not explicitly log the exception. Add structured exception
  logging with the request ID; do not log the request body or credentials.

## Completion checklist

The backend implementation and privacy checks are complete. The roadmap's “Añadir logs
sin información sensible” task is complete; Azure collection and operational controls
remain deployment work tracked under Milestone 13:

- [x] Configure structured JSON application logs to stdout/stderr with environment,
  version, event name, and request/correlation ID.
- [x] Disable or replace Uvicorn access logging so query strings and headers are never
  recorded; verify OAuth callback `code` and `state` do not appear in logs.
- [x] Disable SQLAlchemy `echo` in production and verify SQL parameters are not logged.
- [x] Log authentication/security outcomes and unexpected exceptions using safe
  categories and correlation IDs, without tokens, cookies, or message content.
- [x] Add focused tests or checks that exercise OAuth, authentication failures, and
  unexpected errors, then inspect output for sensitive values.
- [ ] Configure Azure log collection, retention, RBAC, and operational alerts
  ([Milestone 13](roadmap.md)).

Request logs use matched route templates and omit raw URLs, headers, and request or
response bodies. Set `APP_VERSION` and `LOG_LEVEL` to override the emitted release
version and logging threshold. The container starts Uvicorn with access logging
disabled, and SQLAlchemy echo is off in all environments.

The corresponding task is tracked in [Milestone 11](roadmap.md).

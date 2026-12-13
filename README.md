# SpendFlow

A procurement demo that turns Claude conversations into persistent purchase requests. Claude reasons outside the application; SpendFlow calls no AI inference API.

## Current scope

A single shared synthetic demo workspace supports login, manually created and MCP-created drafts, editing, submission, human approval and rejection, department budgets, and an audit feed. MCP tools use the same creation service as the REST API. Only draft requests are editable. Approved amounts are checked against the budget under a PostgreSQL row lock.

**Demo only:** The published demo account is intentionally shared and has manager privileges. Anyone with those credentials can alter the demo data. Do not enter sensitive or real financial data. This is not a production-ready multi-tenant or financial authorization system.

## Local setup

Requirements: Python, Node, and optionally PostgreSQL. From the project root:

```sh
python -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
cd backend
alembic upgrade head
MCP_API_KEY=your-long-random-key SECRET_KEY=your-long-random-session-secret uvicorn app:app --reload
```

The local default database is SQLite for development. When present, Neon CLI’s ignored `.env.local` supplies `DATABASE_URL`; an explicitly set environment variable takes precedence. Set `DATABASE_URL` to PostgreSQL for deployment. Visit http://localhost:8000. Demo login: `demo@spendflow.app` / `SpendFlowDemo2026!`. The application seeds five department budgets at first startup.

## Deployment

See [deployment instructions](docs/DEPLOYMENT.md). Render uses `render.yaml` and a multi-stage Dockerfile. Never commit database connection strings, session secrets, or MCP credentials. Free services have usage limits and may sleep.

## MCP

Set a strong `MCP_API_KEY`. The remote Streamable HTTP endpoint is `/mcp/` and requires `Authorization: Bearer <MCP_API_KEY>`. It exposes `create_purchase_request` and `list_purchase_requests`. No approval tool is exposed. Configure Claude's custom connector with that endpoint and the Bearer credential where supported. Actual Claude compatibility and invocation remain unverified until tested against a deployed service.

## Test

```sh
pip install pytest httpx
PYTHONPATH=backend pytest backend/tests -q
npm --prefix frontend run build
```

The integration test starts a local HTTP server and exercises REST and MCP using a temporary SQLite database; The same workflow and a competing-approval test also passed against a temporary PostgreSQL 16 instance. Cloud deployment requires separate verification.

## Architecture

```mermaid
flowchart LR
  C[Claude] -->|MCP over HTTPS| M[MCP tools]
  B[React browser] -->|REST| A[FastAPI]
  M --> S[Shared purchase service]
  A --> S
  S --> D[(PostgreSQL)]
```

## Limitations

Single demo workspace and user, public demo credentials, no email verification, role management, full vendor directory, CSV export, analytics charts, or multi-tenant isolation. MCP uses a shared static credential rather than user-specific OAuth. Cloud PostgreSQL deployment, comprehensive browser layout, actual Claude connector usage and public hosting are not yet verified. Generated budgets and all data are synthetic.

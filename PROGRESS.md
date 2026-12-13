# SpendFlow progress

## Completed locally
- React interface with demo login, request creation and draft editing, approvals, department budgets, audit activity and connection instructions.
- FastAPI API, deterministic Decimal line-item totals, hashed demo password, signed session token, shared purchase creation service, and MCP creation/list tools protected by a bearer credential.
- PostgreSQL-compatible schema, initial Alembic migration, Docker image definition and Render free blueprint.
- Frontend production build succeeded. Initial migration and five tests passed against both SQLite and a temporary PostgreSQL 16 instance. The PostgreSQL run included simultaneous competing approvals: one succeeded and the other was rejected for insufficient budget. The real HTTP workflow covered MCP initialization, discovery, invocation and REST retrieval.

## Pending and unverified
- Neon and Render accounts, PostgreSQL deployment, public endpoint, actual Claude connector and invocation.
- Production security review and wider browser and responsive testing. Local browser login and dashboard were checked.
- Pitch, recording and actual submission URLs.
- Missing features are listed in README; this is a shared synthetic demo, not production software.
- Docker image built successfully and started against temporary PostgreSQL; `/health` and the frontend returned successful responses. Temporary containers were stopped after testing.
- Linked the existing Neon production branch and applied migration 0001. Verified app health, demo login and five seeded departments against Neon. Neon CLI created an ignored `.env.local`; the app now loads it for local development. Neon Codex plugin installed; restart required to load it.

- Vercel production deployment: https://spend-flow-xi.vercel.app. Verified public login, Neon budgets, authenticated MCP discovery and creation, browser editing and persistence. Actual Claude connector remains pending. GitHub automatic deployment link is not enabled.

- Fixed MCP routing for both /mcp and /mcp/. Verified Claude Free connected, invoked the real create tool for SF-00003, and edited the saved request in the browser; the edit persisted after refresh.

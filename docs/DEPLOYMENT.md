# Deployment

1. Create a free Neon project and obtain its PostgreSQL connection string. Treat it as a secret.
2. In Render, create a Blueprint from the public GitHub repository and choose free resources. Provide `DATABASE_URL` privately using the Neon connection string. Render generates `SECRET_KEY` and `MCP_API_KEY`. Set `PUBLIC_URL` to the final HTTPS service URL (update and redeploy after the URL is known).
3. The container runs `alembic upgrade head` before starting; startup creates the synthetic demo user and department budgets if absent.
4. Open `/health`, sign in with the documented demo credentials, and create and edit a request.
5. In Claude's custom connector settings, enter the public `/mcp/` endpoint and supply the generated MCP key as a Bearer credential. Never commit or publish the key. Verify tool discovery and create a real record through Claude before claiming the integration works.
6. Render Free can spin down after inactivity; wake the app before a demonstration. Confirm provider limits and avoid paid plans.

Do not use this shared demo for real company or financial information. The demo account can change all its data.

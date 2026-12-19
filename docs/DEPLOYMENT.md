# NOVA self-hosted deployment (single-operator preview)

This deployment provides HTTPS for the web client and a private backend network.
The account branch now has email/password registration, short-lived bearer
sessions, refresh-token rotation and per-account SQLite database files. It is
still an early preview, not a public SaaS release: email verification/recovery,
PostgreSQL, OAuth, billing, privacy workflows, load testing and independent
security review are not complete. Do not onboard paying customers yet.

## Requirements

- A Linux server with Docker Engine and the Compose plugin.
- A DNS name whose A/AAAA records point to the server.
- TCP ports 80 and 443 reachable from the internet.
- A supported OpenAI-compatible provider API key.

## Configure

1. Clone this repository on the server.
2. Set `NOVA_DOMAIN=your-domain.example` in the shell environment or an uncommitted
   `.env` file next to `docker-compose.yml`.
3. Copy `backend/.env.example` to `backend/.env`.
4. Set `NOVA_ENV=production`, `NOVA_AUTH_SECRET` (at least 32 random bytes),
   and `AI_API_KEY`. Generate a secret with
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   Keep `NOVA_ALLOW_LEGACY_SHARED_KEY=false`. Set `AI_BASE_URL` and
   `AI_MODEL` if using another compatible provider.
5. Restrict filesystem permissions on `backend/.env`; never commit it.
6. Start with `docker compose up -d --build`.
7. Check `https://your-domain.example/api/health`.

The browser uses the same-origin `/api` path on hosted clients. Caddy strips
that prefix before proxying to FastAPI. Local PC development continues to use
`http://127.0.0.1:8000`.

## Important limitations before public customer onboarding

- User registration, password login, bearer sessions and per-account SQLite
  files are implemented in the current branch, but this is not independently
  security-reviewed and does not yet include email verification or recovery.
- Tenant data is separated into per-user SQLite files under `/data/tenants`.
  This is a prototype isolation boundary, not a substitute for PostgreSQL row
  policies, production migrations, backups and cross-tenant security testing.
- Do not enable the legacy shared API key for public clients.
- Provider OAuth, live Telegram access, Drive/email/calendar adapters, push
  notifications, background sync, billing, account export/deletion, password
  recovery and signed store releases are not implemented.
- Back up the Docker volume `nova_data` and test restore procedures before
  storing important data.
- Use HTTPS only; do not expose port 8000 directly.

This stack is deployment scaffolding, not a claim of security certification or
commercial readiness.

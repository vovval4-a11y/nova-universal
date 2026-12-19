# NOVA self-hosted deployment (single-operator preview)

This deployment provides HTTPS for the web client and a private backend network.
It is **not a public multi-tenant SaaS release**: the current SQLite schema is
global and the API-key model is a shared installation key. Do not give this
instance to unrelated customers or expose a shared key in a browser to operate
a public service.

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
4. Set `NOVA_ENV=production`, a long random `NOVA_API_KEY`, and `AI_API_KEY`.
   Set `AI_BASE_URL` and `AI_MODEL` if using another compatible provider.
5. Restrict filesystem permissions on `backend/.env`; never commit it.
6. Start with `docker compose up -d --build`.
7. Check `https://your-domain.example/api/health`.

The browser uses the same-origin `/api` path on hosted clients. Caddy strips
that prefix before proxying to FastAPI. Local PC development continues to use
`http://127.0.0.1:8000`.

## Important limitations before public customer onboarding

- There is no user registration, per-user authorization, tenant isolation, or
  per-user database partitioning yet. The shared API key is for a trusted,
  single-operator preview only.
- The API key must not be embedded in a public website or mobile binary.
  A production client requires individual user sessions and short-lived tokens.
- Provider OAuth, live Telegram access, Drive/email/calendar adapters, push
  notifications, background sync, billing, privacy/deletion workflows, and
  signed store releases are not implemented.
- Back up the Docker volume `nova_data` and test restore procedures before
  storing important data.
- Use HTTPS only; do not expose port 8000 directly.

This stack is deployment scaffolding, not a claim of security certification or
commercial readiness.

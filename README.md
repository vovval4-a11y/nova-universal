# NOVA — personal AI agent

NOVA is being rebuilt as a cross-device personal AI agent, not a notes-only app.

## Product direction

- One agent interface for web, Windows, Android and iOS.
- An integrations catalog where the user selects each app and each permission.
- Unified memory across authorized sources, with source provenance.
- Agent planning and tool execution with explicit approval for sensitive actions.
- Local desktop companion for user-selected folders and device capabilities.
- Revocable connections and an audit trail.

## Repository

- `web/` — responsive NOVA interface: agent chat, integrations catalog, memory and settings.
- `backend/` — FastAPI foundation, integration registry, permissions, memory API and agent run traces.
- `docs/ARCHITECTURE.md` — target architecture, access model and delivery plan.
- `android/` — Android WebView wrapper with the embedded interface.

## Run backend locally

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Generate a signing secret and place it in NOVA_AUTH_SECRET in .env:
python -c "import secrets; print(secrets.token_urlsafe(48))"
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs`. The web UI can point to this address in Settings.

## Account authentication branch

The `nova-multitenant-auth` branch adds:
- email/password registration and login (passwords hashed with scrypt + random salt);
- 15-minute HMAC-signed access tokens and rotating 30-day refresh tokens;
- session revocation on logout and basic login attempt throttling;
- a separate SQLite database file per account, including its memory, integrations,
  agent runs, approvals, reminders, audit and selected-file index;
- production mode rejects the legacy installation-wide API key by default;
- web and Android UI account forms with session refresh.

This is an initial implementation, not a completed commercial identity platform:
email verification, password recovery, MFA, account export/deletion, PostgreSQL,
security review and broader cross-tenant endpoint tests remain open. Local PC
accounts are local to that backend instance; cloud sync requires a hosted backend.

## Deployment

A Docker Compose + Caddy HTTPS deployment scaffold is available in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). It now persists the auth database and per-account workspaces, but remains a preview and is not approved for public paid customer onboarding.

## Current implementation status

The repository contains a working engineering prototype with local memory and file indexing, an OpenAI-compatible agent loop, Telegram JSON export import, approval-gated actions (currently only `create_reminder` and `save_memory` are executable), reminders, run history and audit events. The account-auth branch adds registration/login, rotating sessions and per-account SQLite workspace files. Reminder records are stored, but push delivery is not implemented. The integration catalog still contains setup placeholders: saved scopes do not mean OAuth or live provider access. The project remains **not market-ready**: email verification/recovery, MFA, account export/deletion, PostgreSQL migrations, real provider OAuth, live Telegram personal-session connector, cloud sync, billing, legal/privacy workflow, signed store builds, and full device QA are still open.

## Release readiness

Commercial release status: **not ready for public customer onboarding**. The account-auth branch introduces per-account SQLite workspace files and personal bearer sessions, but this first-pass isolation design has not passed independent security review or full endpoint-level adversarial testing. Do not onboard paying customers or claim commercial-grade tenant isolation yet.

- [Commercial release gates](docs/COMMERCIAL_RELEASE.md)
- [Initial threat model](docs/THREAT_MODEL.md)
- [Security reporting and secret handling](SECURITY.md)

A successful build is not proof of production security or store approval. Current Android CI produces a debug APK; iOS CI packages a PWA, not a native IPA. See the release gates for the required credentials, tests, and approvals.

## Security

Never put provider secrets or model API keys in the browser or APK. Use official provider authorization flows, least-privilege scopes, encrypted server-side token storage, per-user isolation, revocation and explicit confirmation before consequential writes.


## New agent operations API

- `GET /v1/actions/pending` — list proposals waiting for the user.
- `POST /v1/actions/{id}/decision` — approve or reject a proposal. Approval executes only the hard-coded safe allowlist: `create_reminder` and `save_memory`. Other action names are rejected.
- `GET /v1/reminders`, `POST /v1/reminders`, `POST /v1/reminders/{id}/complete` — manage reminder records. Times must include an ISO-8601 timezone offset.
- `GET /v1/agent/runs` and `GET /v1/audit` — inspect run history and action audit events.

Approval does not imply that an external email, Telegram message, calendar event, or payment has been sent. Those external connectors and execution adapters are not implemented.

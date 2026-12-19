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
uvicorn app.main:app --reload --port 8000
```

Open `http://127.0.0.1:8000/docs`. The web UI can point to this address in Settings.

## Deployment

A Docker Compose + Caddy HTTPS deployment scaffold is available in [`docs/DEPLOYMENT.md`](docs/DEPLOYMENT.md). It is intended for a trusted single-operator preview only. The current backend is not multi-tenant and must not be exposed as a public customer SaaS with a shared API key.

## Current implementation status

The repository contains a working engineering prototype with local memory and file indexing, an OpenAI-compatible agent loop, Telegram JSON export import, approval-gated actions (currently only `create_reminder` and `save_memory` are executable), a reminders API, agent run history and an audit timeline. Reminder records are stored, but push notifications/background delivery are not implemented. The integration catalog still contains setup placeholders: it does not mean OAuth or live provider access is available. The project is **not market-ready**: there is no multi-tenant identity/isolation, hosted production backend, real provider OAuth, live Telegram personal-session connector, billing, legal/privacy workflow, signed store builds, or full device QA. The integration catalog clearly marks providers that still require setup. Do not treat a saved permission selection as a live connection.

## Release readiness

Commercial release status: **not ready for public customer onboarding**. The current backend is a trusted single-operator preview with a shared SQLite database and installation-wide API key. It has no user accounts or tenant isolation. Do not expose it as a public SaaS or place unrelated customers' data in one instance.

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

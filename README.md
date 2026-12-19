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

## Current implementation status

The repository now contains the first backend and product-interface foundation. It is **not yet a fully working AI agent**: provider OAuth, real Telegram personal-history access, Google/YouTube adapters, local desktop indexing, model planning/tool calling, secure user accounts, cloud sync and production deployment remain to be implemented. The integration catalog clearly marks providers that still require setup. Do not treat a saved permission selection as a live connection.

## Security

Never put provider secrets or model API keys in the browser or APK. Use official provider authorization flows, least-privilege scopes, encrypted server-side token storage, per-user isolation, revocation and explicit confirmation before consequential writes.

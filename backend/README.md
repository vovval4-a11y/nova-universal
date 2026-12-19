# NOVA backend foundation

FastAPI service that establishes the first real backend boundary for NOVA.

## Run locally

    cd backend
    python -m venv .venv
    # Windows: .venv\Scripts\activate
    # macOS/Linux: source .venv/bin/activate
    pip install -r requirements.txt
    cp .env.example .env
    uvicorn app.main:app --reload --port 8000

Open http://127.0.0.1:8000/docs.

In development, an empty API key permits local testing. Before remote deployment, set a long random NOVA_API_KEY, configure CORS to the exact frontend origin, and put the API behind HTTPS. Do not expose the development server directly to the public internet.

## Implemented

- SQLite persistence for integration selections, memories, and agent run traces.
- Integration catalog with explicit permission scopes.
- Connect/disconnect records. OAuth and provider-specific login are not falsely represented as complete.
- Full-text memory search (SQLite FTS5).
- Agent run recording and local memory retrieval.
- Health and system status endpoints.

## Not implemented yet

Provider OAuth callbacks, Telegram personal-account history access, cloud sync accounts, vector embeddings, LLM planning/tool calling, desktop filesystem agent, mobile native permissions, production authentication, encryption/key management, and deployment. The API intentionally reports these limitations rather than pretending connectors are live.


## AI agent configuration

NOVA's agent endpoint supports an OpenAI-compatible Chat Completions API with tool calling.
Configure these variables on the backend host (never in the browser or APK):

- `AI_BASE_URL`: provider API root, default `https://api.openai.com/v1`
- `AI_API_KEY`: secret provider key
- `AI_MODEL`: model name that supports function/tool calling

The current tools are deliberately limited to searching NOVA memories, searching explicitly indexed local documents, and proposing an action for user approval. The agent does not execute external side effects. An action proposal is stored as pending; a real connector and executor must be implemented and tested before it can run.

## Desktop file index

The desktop API indexes only folders explicitly added by the user. It supports TXT, Markdown, CSV, JSON, LOG, HTML, PDF, DOCX, XLSX and PPTX, with an 8 MiB per-file limit and a 2,500-file scan limit. It does not follow symlinks or index common credential/system directories. Reindexing removes stale entries only after a complete scan. Removing a location deletes the index, not original files.

This is an early desktop indexing module, not yet a full-device crawler or background watcher. Android now uses the Storage Access Framework to index user-selected folders on-device (text formats only). The iOS PWA imports user-selected text files from Files into IndexedDB; iOS does not permit unrestricted folder crawling or reliable continuous background indexing.

## Release status

This repository is not yet production-ready. Before public launch, complete multi-user authentication, per-user encrypted storage, production hosting and TLS, backups and deletion workflows, provider OAuth integrations, complete iOS native app/document-provider workflow, mobile background indexing, billing, privacy/terms pages, crash reporting, store metadata, signed release builds and device testing. The current Android workflow creates a debug APK; it is not a Play Store-signed release.


## AI agent configuration

NOVA's agent endpoint supports an OpenAI-compatible Chat Completions API with tool calling.
Configure these variables on the backend host (never in the browser or APK):

- `AI_BASE_URL`: provider API root, default `https://api.openai.com/v1`
- `AI_API_KEY`: secret provider key
- `AI_MODEL`: model name that supports function/tool calling

The current tools are deliberately limited to searching NOVA memories, searching explicitly indexed local documents, and proposing an action for user approval. The agent does not execute external side effects. An action proposal is stored as pending; a real connector and executor must be implemented and tested before it can run.

## Desktop file index

The desktop API indexes only folders explicitly added by the user. It supports TXT, Markdown, CSV, JSON, LOG, HTML, PDF, DOCX, XLSX and PPTX, with an 8 MiB per-file limit and a 2,500-file scan limit. It does not follow symlinks or index common credential/system directories. Reindexing removes stale entries only after a complete scan. Removing a location deletes the index, not original files.

This is an early desktop indexing module, not yet a full-device crawler or background watcher. Android and iOS require their own platform-native document-provider implementations; a browser cannot bypass mobile OS sandboxes.

## Release status

This repository is not yet production-ready. Before public launch, complete multi-user authentication, per-user encrypted storage, production hosting and TLS, backups and deletion workflows, provider OAuth integrations, mobile document-provider integration, background indexing, billing, privacy/terms pages, crash reporting, store metadata, signed release builds and device testing. The current Android workflow creates a debug APK; it is not a Play Store-signed release.

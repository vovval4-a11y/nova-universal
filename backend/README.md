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

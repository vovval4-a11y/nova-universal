# NOVA — product and technical architecture

## Product definition

NOVA is a cross-device personal AI agent with a user-controlled digital context. It connects services and selected device resources, indexes authorized data into a unified memory layer, answers questions with source references, and performs approved actions.

It is not a notes app. Notes are only one optional source and one native capability.

## Access and consent model

1. Each integration has a provider identity, connection status, granted scopes, token lifecycle, and revoke operation.
2. Request the narrowest scopes that support the selected capability. Explain each scope in plain language.
3. Read access and write/action access are separate.
4. High-impact actions (send message/email, delete, publish, spend, change sharing) require a fresh confirmation.
5. Every agent tool call is recorded with source, arguments, result, timestamp, and approval state.
6. Users can inspect, pause, or revoke every connection.
7. No hidden scraping, credential collection, or bypass of provider controls.

## Core services

- Client apps: Web/PWA, Windows/macOS/Linux desktop shell, Android, iOS.
- API gateway: identity, sessions, rate limits, tenant isolation.
- Agent orchestrator: intent classification, planning, tool selection, execution loop, bounded retries.
- Integration hub: provider adapters implementing a common capability contract.
- Memory service: ingestion, normalization, deduplication, metadata, source provenance, full-text and semantic retrieval.
- Action service: permission checks, confirmation tickets, idempotency, audit log.
- Sync/worker service: scheduled imports, webhooks, incremental cursors, retry queue.
- Storage: PostgreSQL for product data; object storage for files; vector index for embeddings; Redis/queue for jobs.

## Integration contract

Every adapter should expose capabilities(), begin_connect(), complete_connect(), sync(), search(), execute(), and revoke(). Provider-specific implementations must validate scopes and retain source provenance.

Initial adapters:
- Telegram: user-authorized client session or explicit Telegram export import. Bot API is not equivalent to personal account history.
- Google Drive: OAuth, selected scopes, incremental sync.
- YouTube: public Data API and OAuth for private account resources.
- Local files: signed local desktop agent; user-selected directories; OS permissions.
- Notes: native NOVA store.
- Email/calendar: provider OAuth with narrow scopes and explicit confirmation for writes.

## Data model (target)

User, Device, IntegrationConnection, GrantedScope, SecretReference, SyncCursor, SourceItem, MemoryChunk, Embedding, AgentRun, ToolCall, Approval, AuditEvent.

Every indexed chunk retains provenance: provider, original item ID, URL/path if available, timestamp, permissions, and sync version. Deleting a connection must stop future sync and offer deletion of imported copies.

## Agent execution loop

1. Parse request and identify intent.
2. Retrieve relevant memory and authorized source capabilities.
3. Produce a structured plan with expected data access and proposed actions.
4. Check scopes and policy for every tool.
5. Read operations may run automatically within granted scopes.
6. Mutating or high-impact operations wait for user confirmation.
7. Execute with idempotency keys and bounded retries.
8. Verify the result and report evidence, sources, and any failures.
9. Persist a trace and allow the user to inspect it.

## Delivery sequence

### Phase 1 — backend and app shell
API, persistence, integration catalog, permissions UI, chat shell, memory ingestion/search, local development setup.

### Phase 2 — first real integrations
Google Drive OAuth, local desktop agent and selected-folder indexing, Telegram export importer. Then Telegram user-session integration only if provider terms, security, and account flow are acceptable.

### Phase 3 — AI agent
Provider abstraction, structured tool calling, source-grounded answers, run traces, confirmation workflow, action registry.

### Phase 4 — sync and mobile
Accounts, secure token storage, background sync, device pairing, Android/iOS clients, push notifications.

### Phase 5 — production hardening
PostgreSQL, encryption/KMS, tenant isolation, tests, monitoring, backups, rate limits, threat model, deployment, signed builds.

## Current implementation truth

The repository's earlier web app is a local notes prototype. This backend foundation is the first architectural step, not a finished AI agent. The initial API currently persists local integration selections, notes/memories, and agent run traces. Provider OAuth, real cross-app access, AI tool execution, and production auth still need implementation.

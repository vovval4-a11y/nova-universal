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


## Device Intelligence — whole-device file discovery and proactive reminders

This is a first-class NOVA capability, not an optional notes feature.

### User experience

- A Devices screen lists every paired device and the exact folders/categories NOVA is allowed to inspect.
- "Connect device" starts a platform-specific permission flow. "Maximum access" means the broadest access the operating system and provider legitimately allow, not bypassing OS sandboxing or silently reading private app data.
- Search accepts natural language: "find the latest maths homework PDF", "the presentation I edited last week", "documents mentioning the apartment contract".
- Results show filename, device, folder, modified date, file type, and why the result matched. Opening a result uses the operating system's file handler.
- A background indexer watches for changes where the OS allows it, then updates the index incrementally instead of repeatedly scanning everything.
- The reminder engine can suggest reminders based on dates, deadlines, meeting details, invoices, assignments, and explicit commitments found in authorized content. Suggestions are shown with the original file/message citation and confidence; the user confirms before a reminder is created.
- A dashboard shows new discoveries, duplicate candidates, upcoming extracted dates, and files that could not be indexed.

### Device-specific implementation

**Windows / macOS / Linux**
- Install a signed NOVA Desktop Companion. The user chooses folders or grants OS-level full-disk permission if they explicitly want it.
- Use filesystem watchers (for example, ReadDirectoryChangesW on Windows and FSEvents on macOS) plus a scheduled reconciliation scan.
- Extract text and metadata from supported formats: PDF, DOCX, XLSX, PPTX, TXT, Markdown, HTML, and image OCR. Keep original files in place; index content and metadata.
- Never index browser profiles, password stores, app sandboxes, or private application databases by default. Each location needs explicit selection and a clear permission explanation.

**Android**
- Use Android Storage Access Framework for user-selected folders and documents, plus separately requested media permissions where appropriate.
- Use MediaStore for media categories granted by the user.
- WorkManager performs best-effort incremental indexing; Android may defer background work. Do not promise continuous whole-device scanning.
- App-private data belonging to Telegram, WhatsApp, mail clients, and other apps is not readable merely because NOVA is installed. Use those apps' official APIs, exports, or share-to-NOVA flows.

**iOS / iPadOS**
- Use document-picker / Files-provider access to files and folders explicitly selected by the user, and Photos permission for selected photo-library access.
- iOS sandboxing prevents NOVA from silently crawling all files or other apps' private storage. Background refresh is OS-controlled and cannot guarantee continuous scans.
- For broad cross-app context, use provider APIs, share extensions, and explicit imports rather than claiming unrestricted device access.

### Indexing pipeline

1. Discover permitted locations and record the permission grant and device identity.
2. Enumerate files and collect safe metadata (path, name, size, MIME/type, timestamps, hash).
3. Extract text using format-specific parsers; OCR images only when enabled.
4. Chunk and index text; attach device, file path, modification time, content hash, and permission provenance to every chunk.
5. Deduplicate by content hash while preserving all known file locations.
6. Re-index changed files and remove stale index entries when files disappear or access is revoked.
7. Search with lexical + semantic retrieval; return exact file locations and relevance explanations.
8. Detect candidate dates/tasks and create reminder suggestions, never silently turning uncertain text into calendar events.

### Proactive reminder safeguards

- Distinguish a definite deadline ("submit by Friday") from a vague date mention ("Friday might work").
- Show the source excerpt, file name, date interpretation, and confidence.
- Ask the user to confirm time zone and reminder timing when ambiguous.
- Avoid duplicate reminders and allow dismiss/snooze/edit.
- Do not infer sensitive personal conclusions from files. The user can exclude folders, file types, and individual documents.
- Provide pause, per-folder controls, a full activity log, and delete-index controls.

### Core entities to add

Device, DevicePermission, IndexedLocation, IndexedFile, FileVersion, ExtractedChunk, IndexJob, ReminderCandidate, Reminder, and DeviceAuditEvent. All entities are scoped to a user and device; no global shared index.

### Release acceptance criteria

- Find a file by partial name, content phrase, file type, approximate date, and semantic description.
- Show a verified path and open the correct file on the originating device.
- Incrementally detect file creation, edits, renames, and deletion in permitted locations.
- Work offline for local search after indexing.
- Create a reminder only after presenting the evidence and receiving confirmation.
- Revoke a folder/device permission and delete its indexed content on request.
- Display clear platform limitations instead of claiming full access where an OS does not provide it.

# NOVA threat model (initial)

## Assets
- User prompts, chat history, memories, imported documents, file indexes.
- Provider OAuth tokens and model API keys.
- Device pairing credentials and selected-folder permissions.
- Agent proposals, approvals, action results, audit events.
- Billing identity and subscription records (not implemented).

## Trust boundaries
- Browser/mobile client to NOVA API.
- NOVA API to model provider.
- NOVA API to external provider APIs.
- Local desktop/mobile indexer to cloud backend.
- User-controlled documents/messages to the model context.
- One customer account to another customer account (tenant boundary; not implemented).

## Primary threats and required controls

| Threat | Required controls |
|---|---|
| Cross-customer data disclosure | Per-user ownership on every row, tenant-scoped queries, authorization tests |
| Stolen API/session token | Short-lived tokens, refresh rotation, revocation, secure storage, rate limits |
| Provider token leakage | Encrypted token vault, no client-side secrets, redaction, rotation |
| Prompt injection in imported content | Treat source text as untrusted, tool allowlists, permission checks outside model, confirmation |
| Unauthorized consequential action | Fresh confirmation, exact action summary, idempotency, post-action verification |
| Malicious or oversized files | File type allowlist, size/time limits, parser isolation, malware scanning where appropriate |
| Local file over-collection | Explicit folder selection, exclusions, permission inventory, pause/revoke/delete |
| Model-cost abuse | Per-user quotas, request limits, timeouts, usage accounting, budget alerts |
| Supply-chain compromise | Dependency pinning/review, automated vulnerability scans, minimal CI permissions |
| Data loss | Encrypted backups, restore drills, retention/deletion policy |

## Current known gaps

- No user identity or tenant isolation.
- Shared SQLite database and shared installation API key.
- Provider OAuth/token vault not implemented.
- No production rate limiting, quotas, or billing.
- No independent penetration test or security certification.
- Reminder records do not trigger notifications.
- Some integrations are catalog placeholders, not live connectors.

## Security principle

The model is not an authorization boundary. Every tool invocation must be independently authorized by deterministic server-side code using the authenticated user's identity and granted scopes.

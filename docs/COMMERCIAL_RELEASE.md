# NOVA commercial release readiness

Last reviewed: 2026-12-19

## Release decision

**NO-GO for public customer onboarding.** Current builds are engineering previews. This document is a release gate, not a claim that the listed controls are implemented.

The most important blocker is the backend data model: the current service has one shared SQLite database and an installation-wide API key. There is no account identity, tenant isolation, or per-user authorization. A public deployment would risk exposing one customer's data to another.

## What exists today

- Responsive web interface used by desktop and mobile shells.
- FastAPI backend with SQLite full-text search.
- Local memories, selected-folder indexing, and Telegram JSON export import.
- OpenAI-compatible model integration configured on the backend.
- Bounded tool-calling loop and approval queue.
- Only create_reminder and save_memory are executable approved actions.
- Windows portable package, Android debug APK, and iOS/iPadOS PWA package workflows.
- Docker Compose/Caddy deployment scaffold for a trusted single-operator preview.

## Mandatory P0 gates — before any public customer data

- [ ] Replace the shared API key with individual user identity and short-lived sessions/tokens.
- [ ] Add tenant/user ownership to every record and enforce it in every query and mutation (memories, FTS rows, files, devices, integrations, runs, approvals, reminders, audit).
- [ ] Add automated cross-tenant authorization tests for every endpoint; prove one account cannot read, modify, enumerate, or delete another account's data.
- [ ] Add secure registration/login, email verification, password reset, session revocation, MFA option, abuse controls, and rate limiting.
- [ ] Move from SQLite single-instance storage to a production database with migrations, backups, restore drills, and retention controls.
- [ ] Encrypt provider tokens and sensitive data at rest using managed keys; implement rotation and least-privilege service access.
- [ ] Add account export, account deletion, source disconnection, imported-data deletion, and documented retention periods.
- [ ] Complete threat modelling, dependency review, secret scanning, penetration testing, and incident-response procedures.
- [ ] Add server-side quotas, request/body limits, timeouts, cost controls, and abuse monitoring for model calls.
- [ ] Remove development defaults and verify production startup fails closed when any required secret/configuration is absent.

## Mandatory P1 gates — before describing NOVA as a full personal agent

- [ ] Implement provider OAuth flows with state/PKCE, exact redirect URI validation, scope review, token refresh, revocation, and encrypted token storage.
- [ ] Implement and test each provider adapter end-to-end. A catalog entry or saved scope selection must never be shown as a live connection.
- [ ] Implement Telegram only through supported user-authorized flows or explicit exports; do not claim a bot token can read a user's entire personal history.
- [ ] Add background sync with cursor checkpoints, retries, deduplication, deletion propagation, and user-visible sync status.
- [ ] Add a real action executor registry with allowlists, idempotency, fresh confirmation, post-action verification, and audit trails.
- [ ] Implement reminder delivery and notification permissions, or clearly label reminders as stored records only.
- [ ] Add device pairing, per-device authorization, revocation, secure local-agent communication, and permission inventory.
- [ ] Add semantic retrieval only with provenance, deletion propagation, and retrieval evaluation.
- [ ] Test prompt-injection resistance for untrusted emails, chats, documents, and web content.

## Platform release gates

### Windows / desktop
- [ ] Package a signed installer, not only a ZIP launcher.
- [ ] Add auto-update with signature verification and rollback.
- [ ] Run clean-machine install/uninstall/upgrade tests on supported Windows versions.
- [ ] Define and test local database backup, restore, and data deletion.

### Android
- [ ] Configure a privately controlled upload/signing key; store it only in protected CI secrets.
- [ ] Build a signed release AAB and verify signing identity/reproducibility.
- [ ] Complete Play Console listing, Data safety form, privacy policy, content rating, permissions declaration, and closed testing.
- [ ] Test install, upgrade, permissions, background work, file picker, network failure, and data deletion on physical devices.

### iOS / iPadOS
- [ ] Current artifact is a PWA, not a native IPA.
- [ ] Decide whether PWA distribution is acceptable for the first release or build a native iOS client.
- [ ] For App Store distribution, use macOS/Xcode, Apple Developer membership, signing certificates/profiles, App Store Connect, privacy disclosures, and device testing.
- [ ] Verify Files picker, PWA install, service worker updates, storage persistence, and offline behavior on supported iOS versions.

## Commercial and legal gates

- [ ] Confirm legal entity/merchant of record, tax treatment, and countries served.
- [ ] Publish reviewed Terms of Service, Privacy Policy, cookie/analytics disclosure (if used), and support contact.
- [ ] Complete applicable privacy obligations for target markets, including lawful basis, processor agreements, international transfers, and data-subject request handling.
- [ ] Publish transparent AI-provider/subprocessor and retention disclosures.
- [ ] Add billing, subscription lifecycle, cancellation, refunds, invoices/tax handling, and payment-webhook verification only after legal/payment-provider setup.
- [ ] Add support process, status page, incident communications, and service-level expectations.

## External inputs that cannot be fabricated by code

A release owner must supply and control:
- domain and production hosting account;
- model provider account and API key;
- OAuth app credentials and approved redirect domains for each provider;
- Android signing key and Play Console account;
- Apple Developer account and macOS/Xcode signing environment for native iOS;
- legal business identity, support contact, privacy/terms review, and payment provider.

Never send private signing keys, account passwords, or production API keys in chat or commit them to the repository.

## Recommended staged launch

1. Private alpha: one trusted operator, local data, no unrelated customers.
2. Closed beta: only after P0 gates; invited testers, documented limits, monitored support.
3. Paid beta: after P1 gates, platform QA, billing/legal gates, and a rollback plan.
4. General availability: after independent security review, operational readiness, and verified store approvals.

## Release evidence required

A release candidate is not accepted based on a successful compile alone. Attach CI run links and test reports, dependency and secret-scan reports, cross-tenant isolation results, mobile device test matrix, signed artifact checksums and signing identity, restore-drill evidence, and store approval status.

# Security policy

## Current release status

NOVA is an engineering preview, not a public multi-tenant service. The current backend uses one installation-wide API key and a shared SQLite database. Do not expose it as customer-facing SaaS, distribute a shared API key, or store unrelated customers' data in one instance.

## Reporting a vulnerability

Do not publish secrets, personal data, exploit details, or an unpatched vulnerability in a public issue. Use GitHub private vulnerability reporting if enabled; otherwise contact the maintainer privately with the affected version, impact, minimal reproduction, and suggested mitigation. No response SLA or dedicated security team is currently established.

## Secret handling

- Never commit API keys, OAuth client secrets, signing keys, passwords, production databases, or .env files.
- Keep model-provider keys on the backend only. Never embed them in web assets, APKs, or PWA bundles.
- Use separate credentials for development, staging, and production.
- Rotate credentials immediately if exposed.
- Use least-privilege provider scopes and revoke unused connections.

## Data handling

- Only index folders and sources explicitly selected by the user.
- Do not index OS credential stores, browser profiles, password databases, or other apps' private sandboxes.
- Treat imported messages and documents as untrusted content, not executable instructions.
- Require fresh user confirmation for consequential writes.
- Complete deletion and revocation workflows before onboarding external customers.

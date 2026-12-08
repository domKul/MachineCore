# MachineCore — security design

Status: baseline design; implementation must be threat-modelled and verified before production.

## Identity, sessions, and API authorization

Stage 2 implements the custom email user, Argon2-first password hashing, verified-email authentication, same-origin Django sessions with CSRF protection, neutral login/reset responses, scoped throttling, hashed single-use invitations, and backend organization role checks. Session organization context and membership are revalidated on each request. The default local email backend prints messages to the backend console; production email transport and deployment security settings must be configured before production use.

- Use a custom Django `AbstractUser` model from the initial schema, email login, Argon2 password hashing, verified email and secure password reset/invitation flows.
- Prefer same-site Django sessions: `HttpOnly`, `Secure` in production, deliberate `SameSite`, session rotation after authentication/privilege changes, expiry and server-side invalidation.
- Protect unsafe browser requests with Django CSRF middleware and a same-origin frontend/API deployment. CORS is deny-by-default; allow only configured origins if separation requires it.
- Do not put session credentials or bearer tokens in `localStorage`. Do not send user cookies or credentials to supplier sites.
- Apply login/reset throttles, neutral login errors, secure reset tokens, audit events, and session revocation on account disablement.
- Every endpoint authorizes action, organization membership, role and object/project scope in backend code. UI visibility is not security.
- Generate and review an OpenAPI contract; avoid exposing internal model fields or unrestricted object lookup.
- Admin and platform powers are distinct from organization roles; administrative access is logged and constrained.

## URL import: threat model and SSRF controls

The import endpoint is a high-risk server-side request boundary. A user-controlled URL must never reach an unrestricted HTTP client or browser.

1. Allow only `http` and `https`; reject credentials in URL, unsupported ports/schemes, malformed and ambiguous IP literal encodings, and excessive URL length.
2. Normalize hostname with IDNA handling, resolve all A/AAAA answers, and reject loopback, private, link-local, multicast, unspecified, reserved and IPv4-mapped IPv6 addresses. Block known metadata endpoints and internal service names/ranges.
3. Connect only to a validated address while preserving correct Host/TLS SNI. Verify the actual peer address. Re-resolve and revalidate on every connection and redirect; cap redirect count. Disable automatic proxy/environment configuration unless the proxy itself enforces equivalent destination policy.
4. Protect against DNS rebinding by pinning a validated resolved address for each request and checking the connected peer; repeat validation per redirect/retry. If the chosen client cannot enforce this, use an egress proxy/firewall that denies private/internal ranges.
5. Set strict connect/read/total timeouts, response byte limits, content-type allowlist, decompression limits, redirect limits, and per-domain concurrency/rate limits. Do not recursively fetch arbitrary embedded assets.
6. Never forward cookies, authorization headers, client certificates, or request credentials. Do not download executable content or open local files.
7. Respect site terms and access controls. No CAPTCHA, login, paywall, anti-bot or other access-control bypass. On denial/uncertainty, return a manual-review state.
8. Log normalized domain, adapter/method, outcome, duration and safe error code. Avoid query parameters, full sensitive URLs, fetched HTML, credentials, or personal data in normal logs.

### Playwright isolation

Use only after generic HTTP extraction is insufficient and the source permits automation. Run in a separate worker/container with read-only root filesystem, unprivileged user, no Docker socket, no host mounts except an isolated temporary directory, CPU/memory/time/process limits, and network egress allowlist/proxy blocking internal ranges. Block access to service networks, metadata addresses, localhost and arbitrary ports. Use a fresh browser context per job, no persistent profile, no user cookies, downloads disabled, request/resource budgets, page/worker timeouts, and browser sandbox enabled. Do not execute user-supplied scripts. Validate every navigation and redirect at the network layer, not only in page code. Destroy context and temporary files after each job. Treat extracted content as untrusted text; sanitize before display.

## File storage

- Store under backend-generated opaque keys beneath an organization/project-specific private volume path. Never accept physical paths from the client.
- Validate filename, extension, MIME and file signature where practical; enforce size/quota and path traversal protections; calculate checksum.
- Upload to a temporary/quarantine location, scan when configured, atomically finalize, then persist metadata. Reconcile orphaned files and missing metadata.
- Download via an authorization-checked backend endpoint (or short-lived signed URL only if a future private object store is approved). No public listing.
- Do not execute or automatically render unknown formats. Serve untrusted content with safe content disposition and MIME handling.
- Backups are encrypted and access-controlled; define retention and test restore.

## Secrets, dependencies, and audit

Secrets live in deployment secret storage/environment, not Git or client bundles. Rotate credentials and use least-privilege DB/service accounts. Pin dependencies, scan Python and frontend dependencies, run static security checks, and review updates. Audit role changes, invitations, exports, downloads of sensitive records, approvals, and administrative actions. Logs must not become a second source of tenant data.

## Residual risks and limitations

No design can guarantee reliable extraction from every public site. Sites may block requests, require authentication/CAPTCHA, change markup, expose ambiguous prices or variants, or forbid automation. Manual review or an official integration is the safe outcome. RLS and network egress controls require deployment-specific verification. Antivirus scanning and offsite backup depend on selected services and operational ownership.

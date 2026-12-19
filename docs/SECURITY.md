# MachineCore — security design for v2.0

Status: v2.0 architecture baseline accepted on 2026-12-09. Threat-model and verify each implementation before production. Tenant boundaries apply to every API, file and background operation.

## Identity, sessions and authorization

- Use a custom Django `AbstractUser` from the first migration, normalized unique email, Argon2, email verification, invitation, password reset and deactivation flows.
- Provision the first platform administrator only through the explicit runtime-secret bootstrap command. Platform administrator cross-tenant access is distinct from company membership and all mutations remain audited.
- Directly provisioned company users receive a temporary password, are marked for forced password change, and are blocked server-side from other APIs until they change it.
- The temporary password is sent to the user by email with the login link. It is never included in API responses or audit events. SMTP failure rolls back account creation. See ADR 0018.
- Account password resets use the same HTML and text email templates. SMTP failure rolls back the password reset. Account suspension remains effective if its notification fails, and the administration panel shows a warning. See ADR 0019.
- Platform administrators can send a rate-limited, fixed plain-text test email to a specified address. It contains no links, credentials, or user-supplied message content.
- Use same-site Django sessions with `HttpOnly`, production `Secure`, deliberate `SameSite`, session rotation and server-side invalidation. Protect unsafe requests with CSRF middleware. Keep CORS deny-by-default.
- Login defaults to a browser-session cookie. “Zapamiętaj logowanie” enables a persistent cookie for `SESSION_COOKIE_AGE` seconds, 14 days by default. Logout and account revocation still invalidate the server session.
- Do not put session credentials or bearer tokens in `localStorage`; do not forward user cookies, authorization headers or client certificates to external sites.
- The optional remembered login stores only the email address in that browser's local storage. Unchecking the option removes it. Passwords and session tokens are never stored there.
- Apply login/reset throttles, neutral login errors, secure single-use reset/invitation tokens and session revocation when an account is disabled.
- Password recovery links open the password reset form. Successful recovery invalidates existing sessions and the used link. Previously issued links using `/reset-password` remain supported.
- Authorize every action against organization membership, role, project scope and object ownership in backend code. UI visibility is not security.

## Manual price AI: trust boundary and SSRF

The user-provided product URL is a server-side request boundary. Validate it in the backend fetch adapter and at the network egress boundary; do not pass it directly to an unrestricted HTTP client or browser.

1. Allow only `http`/`https`; reject URL credentials, malformed/ambiguous IP literals, unsupported ports and excessive URL length.
2. Resolve A and AAAA records and reject loopback, private, link-local, multicast, unspecified, reserved, IPv4-mapped IPv6, cloud metadata and internal service destinations.
3. Pin a validated address for each connection, preserve Host/TLS SNI, verify the connected peer and revalidate every redirect/retry. Cap redirect count. Do not rely on page-script checks alone.
4. Defend against DNS rebinding. If the chosen client cannot pin and inspect peer addresses, enforce equivalent policy in an egress proxy/firewall.
5. Apply connect/read/total deadlines, response byte and decompression limits, content-type policy, concurrency/rate limits and a maximum number of links per job. Do not recursively fetch embedded assets by default.
6. Never forward cookies, credentials, proxy credentials or client certificates. Do not download executable content or open local files.
7. Respect source terms and access controls. No CAPTCHA, login, paywall, anti-bot or other access-control bypass. Return an explicit manual-review/failure state when blocked or ambiguous.
8. Log a safe domain, method, outcome, duration and error code. Avoid full query-bearing URLs, fetched HTML, credentials and personal data in normal logs.

## Prompt injection and AI output integrity

- Treat fetched pages and embedded instructions as untrusted data. Extract only bounded content needed to identify product and price; label it as quoted source data in the model prompt.
- Give the model no tools, database access, filesystem access, secrets, user files, tenant search or write capability. The AI integration returns a strict schema only.
- Model output is a proposal. Backend validates product identity, selected variant, unit, amount, currency, tax basis, source and observed time. It does not infer a missing price or tax basis.
- The user reviews old/proposed values and approves selected results. Approval rechecks tenant, folder, permissions and captured price version, then writes price and history atomically.
- Keep provider API keys server-side. Send only minimal item identity and bounded public page content. Handle missing key without breaking the rest of the application.
- Use test doubles and saved fixtures in CI; never make paid/live AI calls in standard CI.

## Optional Playwright isolation

Use only when a permitted source demonstrably requires JavaScript rendering. Run separately with an unprivileged user, read-only root, no Docker socket or host data mounts, fresh profile per job, browser sandbox enabled, strict CPU/memory/time/process and page/resource budgets, downloads disabled, and controlled egress blocking private/internal destinations. Validate all navigations/redirects at the network layer. Destroy temporary state after each job. Do not execute user-supplied scripts.

## File storage

- Use opaque backend-generated keys under a private persistent volume. Never accept physical paths from the client or expose a public directory listing.
- Validate filename, extension, MIME and signature where practical; enforce upload and organization quotas; calculate checksum; prevent traversal and archive bombs.
- Stage bytes in a temporary/quarantine location, scan when configured, finalize atomically and then persist metadata. Reconcile orphaned bytes and missing metadata.
- Authorize every upload, preview, move and download. Serve unknown or active content as attachment with safe content disposition and MIME handling. Do not execute uploaded files or automatically unpack archives.
- Store only supported safe previews in the application. Render PDF, PNG/JPEG/WebP, UTF-8 TXT/CSV, DOCX and XLSX in a sandboxed frame. DOCX/XLSX previews extract text and cached cell values into escaped static HTML; do not execute macros, formulas, embedded objects, external relationships or scripts. Bound ZIP entry count, expanded size and XML size, reject DTD/entity declarations, and serve malformed or oversized documents as a static preview error. Engineering formats without a safe viewer remain downloads.

## Secrets, dependencies and audit

Secrets live in environment/secret storage, never Git or client bundles. Use least-privilege DB and service accounts. Pin dependencies; scan dependency, static and container risks in CI. Audit invitations, role changes, exports, sensitive downloads, price approvals and administrative actions. Logs must not become a second source of tenant content.

## Residual risks

No design guarantees price extraction from every public page. Source terms, bot protections, layout changes, variant ambiguity and incomplete data can require manual entry. SSRF protection also depends on deployment egress controls. File scanning, backup encryption and key custody depend on selected services and operational ownership.

After a successful forced password change, the response returns the updated session identity. The persistent application shell updates its user state before navigation, and the server middleware continues to enforce the password requirement. Company archive and deletion actions are inside a collapsed management section and retain their confirmation steps.

## Konta platformy

Wyłączenie w ustawieniach kont platformy blokuje logowanie i unieważnia sesje.
Wyłączenie członkostwa odbiera dostęp wyłącznie do wskazanej firmy. Trwałe
usunięcie konta jest dostępne administratorowi platformy i wymaga potwierdzenia
adresu e-mail. Dane projektowe pozostają zachowane, a odwołania do autora są
usuwane. Szczegóły opisuje ADR 0010.

Komunikat o zawieszeniu konta jest ujawniany po poprawnym sprawdzeniu hasła.
Pozostałe nieudane próby zachowują neutralny komunikat i limit prób.
Konta z uprawnieniami staff lub superuser nie podlegają trwałemu usunięciu.

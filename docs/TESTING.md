# MachineCore — test and quality strategy for v2.0

Status: v2.0 test strategy accepted on 2026-12-09. Test behavior and security boundaries rather than implementation details. Use PostgreSQL for integration tests; SQLite is not a substitute for PostgreSQL constraints or transactions.

## Test layers

- **Domain/unit:** task progress, archive rules, Money/Quantity comparisons, accepted price rules, proposal state transitions and map position validation.
- **Application:** use-case authorization, project plus folder atomic creation, transactional price approval, invitation acceptance, idempotency and audit.
- **Database integration:** PostgreSQL migrations, tenant-aware relationships/constraints, row locking/version checks, concurrent updates, file metadata transactions and job recovery.
- **API:** session login/logout, CSRF, organization switching, roles, project permissions, object scope, stable error format, validation and OpenAPI compatibility.
- **Frontend:** Vitest and React Testing Library for accessible Polish forms, project/folder navigation, map states, empty/loading/error states, task completion and price review.
- **E2E:** Playwright for critical user flows after foundations exist: login/invite, organization switch, create project with folders, map persistence, progress, upload/download, catalog price and manual AI review/approval.
- **Architecture/security:** dependency direction/import-linter, Ruff, mypy or Pyright when adopted, Bandit/pip-audit, frontend dependency audit, secret and container scans, tenant isolation and SSRF suites.

## High-risk test matrices

1. **Tenant boundaries:** at least two organizations; direct/nested IDs, search, filters, pagination, bulk writes, downloads, stale membership and archived resources.
2. **Project workspace:** create project with zero/many named folders atomically; folder archive; task completion/reopening; empty folder 0%; project progress is ratio across all active tasks (not average folder percentage); checklist items/files do not count; map position persists across sessions.
3. **Costs:** Decimal precision/rounding; null vs zero; currency, tax basis and unit mismatch; catalog edits do not change folder price; price history append-only.
4. **Manual AI:** no link means skip; only selected folder processed; duplicate jobs/idempotency; invalid product/variant; uncertain/missing value; manual reject/approve; stale price conflict; partial success and worker restart.
5. **SSRF:** IPv4/IPv6 literals, mapped addresses, DNS answer sets/rebinding, redirect to blocked host, nonstandard ports, metadata/private destinations, proxy environment, oversized/compressed response, decompression bomb and slow response.
6. **Prompt injection:** hostile page content cannot invoke tools, access secrets/files/DB, change tenant scope or cause a write; schema-invalid model response is rejected.
7. **Files:** signature/type mismatch, traversal, malicious filename, quota, partial upload, missing bytes/orphans, archive handling and cross-tenant IDs.
8. **Accounts:** invitation expiry/revocation/replay/wrong email, concurrent acceptance, CSRF, throttling, password reset replay and session invalidation.

External pages and AI use saved fixtures or controlled mocks. CI must not depend on live stores or paid model calls. No test should need a real customer file or production credential.

## Coverage and quality gates

Specification targets: backend overall at least 80%, complex Domain/Application logic at least 90%, plus behavior tests for every critical calculation/security decision. Coverage is a signal, not proof. Required CI checks block merge to protected `main`. Add coverage tooling with the first application test stage and measure real baseline; do not claim a target from unmeasured code.

## CI sequence

1. Backend lint, type checks when configured, Django checks and migration drift check.
2. Backend unit, application, API and PostgreSQL integration tests.
3. Frontend lint, type checks, component tests and production build.
4. Architecture boundary and dependency checks.
5. Dependency, secret, static-security and container scans.
6. Docker image builds and E2E for critical flows where runner services are available.

Never delete or weaken a regression test to get a green pipeline. Keep any flaky infrastructure issue separate from product failure and document the retry policy.

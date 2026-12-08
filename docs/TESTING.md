# MachineCore — test and quality strategy

This document defines planned checks; no test suite is being introduced or run as part of this architecture-only change.

## Test layers

- **Domain/unit:** invariants, value objects, tree cycle prevention, Decimal/VAT/currency handling, revision and price snapshot behavior.
- **Application:** use-case orchestration, transactional behavior, idempotency, job retries, permissions and audit events.
- **Database integration:** PostgreSQL constraints, migrations, transactions, locking/concurrency, tenant composite relationships and RLS if adopted. SQLite is not a substitute for PostgreSQL integration coverage.
- **API:** authentication, CSRF, organization switching, object permissions, schema and safe errors.
- **Frontend:** Vitest and React Testing Library for forms, tables, tenant switch and accessible Polish UX.
- **E2E:** Playwright for critical user flows after foundations exist: login/invite, organization/project access, component/import review, estimate approval, document upload/download.
- **Architecture/security:** Ruff, mypy or Pyright, Import-Linter, Bandit, pip-audit, frontend dependency audit, container scan, secret scan, tenant isolation and SSRF suites.

## High-risk test matrices

1. Two or more tenants: test direct IDs, nested relations, search, filters, bulk actions, exports, reports, files, background jobs and stale membership.
2. Money: Decimal precision, rounding policy, currency mismatch, tax basis unknown/net/gross, unit mismatch, snapshot immutability and FX only when explicitly supplied.
3. Imports: JSON-LD/Offer fixtures, metadata, malformed markup, multiple offers, variants, locale price formats, missing data, HTTP failures, timeout, redirect and parser failures.
4. SSRF: IPv4/IPv6 literals, mapped addresses, DNS answer sets, rebinding, redirect to blocked host, nonstandard ports, metadata/private addresses, compressed oversized body, decompression bomb, slow response, proxy environment variables.
5. Invitations/auth: expiry, revoked/used token, hash storage, wrong identity, concurrent acceptance, CSRF, throttling, reset token replay, disabled account/session.
6. Files: type/signature mismatch, traversal, size limits, partial failures, orphan reconciliation, cross-tenant IDs, malicious filenames.

All external sites use saved fixtures or controlled mocks; CI must not depend on live stores. Hypothesis is appropriate for parsers, money invariants, URL/IP classification and tree structures.

## Coverage and quality gates

Targets from the specification: backend overall at least 80%, Domain/Application at least 90%, and tests for every critical financial calculation. Coverage is a signal, not a substitute for behavior assertions. Required PR checks should block merge. Scope the checks to changed components where safe, while retaining full scheduled validation.

## CI sequence (planned)

1. Formatting/lint and type checks.
2. Unit and application tests.
3. PostgreSQL integration/API tests with migrations.
4. Frontend unit/component tests and build.
5. Architecture dependency checks.
6. Dependency, secret, static-security and container scans.
7. E2E for critical flows where runners support required services.
8. Docker image build and artifact provenance.

Never delete or weaken a regression test just to get a green pipeline. Document flaky infrastructure failures separately from product failures.

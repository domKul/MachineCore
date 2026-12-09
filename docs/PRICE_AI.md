# MachineCore — manual price AI architecture

Status: Stage 0 architecture accepted on 2026-12-09. The only required AI use case is user-initiated price proposals for linked items in one selected folder. Exact provider limits and spend budget remain gated before Stage 6. This replaces the supplier-offer and scheduled-import design in `PRICE_IMPORT.md`; no automation is implicit.

## Ownership and dependencies

Price AI owns `PriceUpdateJob` and `PriceUpdateResult`. It reads a scoped folder/component projection through a Project Workspace/Catalog contract. It does not own catalog prices, supplier records or physical files. Price approval is a Catalog & Costs application use case. Integrations are adapters: a bounded public-page fetcher and a configured model provider (OpenAI API is preferred in v2.0 but remains configurable).

Dependencies: PostgreSQL for durable job/result state; optional Redis and a dedicated worker only if asynchronous processing is needed. Failure of Redis, provider, website or worker must leave existing prices unchanged. Tenant scope is organization + project + folder + item, revalidated at request, processing and approval.

## User flow and job lifecycle

1. An authorized user selects `Zaktualizuj ceny AI` in one folder.
2. Backend collects only active folder rows with an item-specific URL or catalog URL. Rows without URL are recorded as skipped.
3. Backend creates a durable job and per-item results in PostgreSQL with current price versions and an idempotency key.
4. A worker processes the job if enabled. A queue message carries job/result IDs only. The worker reloads scope and state from PostgreSQL.
5. Fetcher validates and reads the requested public URL under SSRF controls. It does not search for other stores or recursively fetch page assets by default.
6. The model receives only bounded relevant page text and minimal component identity. It returns strict JSON: product match, variant, proposed amount, currency, tax basis, sales unit, source URL, observed time, status and uncertainty reason.
7. Backend validates schema and business data. Uncertain/missing/mismatched values remain proposals or failures; no price is guessed.
8. UI shows job progress, prior/proposed values, difference and reason for every item. The user approves selected proposals or rejects them.
9. Approval rechecks tenant, permission, folder/item relationship and captured price version. In one transaction it writes accepted folder price and append-only `PriceHistory`. A stale version returns to review.

Suggested statuses: `queued`, `processing`, `review_required`, `partially_complete`, `complete`, `failed`, `cancelled`; per-item statuses: `proposed`, `skipped_no_url`, `rejected`, `approved`, `uncertain`, `failed`. Exact enums are implementation-stage details.

## Threat boundaries and failure modes

- **SSRF:** validate HTTP(S), hostname/IP and all DNS answers; reject private, loopback, link-local, metadata and reserved ranges; pin and verify peer; revalidate redirect destinations; cap redirects, bytes, decompression, duration and concurrency. Require network egress controls if the HTTP client cannot enforce the policy.
- **Prompt injection:** page text is untrusted quoted data. The model has no tools, database, filesystem, secrets or write ability. Ignore page-provided commands. Parse strict schema and reject unrecognized fields.
- **Data minimization:** do not send user files, internal notes, unrelated components, organization name or credentials. Send only identifiers necessary to check product match and bounded public page content.
- **Source protections:** do not bypass authentication, CAPTCHA, paywalls, bot protections or terms. Blocked/inaccessible pages get a safe reason and manual entry remains possible.
- **Model/site failure:** timeouts, missing key, invalid JSON, unavailable page, ambiguous variant, missing price or model outage leave existing value unchanged. The rest of the application works without AI configuration.
- **Duplicate/retry:** idempotency key and unique job/result constraints prevent duplicate jobs/results. Bounded retries; idempotent handlers; worker restart recovers persisted pending work from PostgreSQL.
- **Concurrency:** price version is captured at job start. Approval refuses overwrite after intervening manual/AI edit and requires fresh review.
- **Cost abuse:** cap items per run, parallelism, body size, tokens/provider spend and retries. Exact limits are open decisions before implementation.

## Worker decision

Stage 6 begins with the simplest processing mode compatible with responsiveness. If work outlives a request, introduce one optional worker and Redis then. PostgreSQL stays the source of truth. No Celery Beat, periodic scan for price refresh, automatic update on link save, or supplier schedule. A recovery command may requeue persisted unfinished manual jobs after restart; it must not create new user jobs.

## Acceptance criteria

- Only a manual action in the selected folder starts work; no-link rows skip.
- Cross-tenant/cross-folder references are rejected at request, worker and approval.
- URL and redirects are protected against SSRF; prompt injection cannot cause tool use or writes.
- Proposals are reviewable; explicit approval is required; failures preserve prior values.
- Currency, tax basis, unit, product variant and price version are validated.
- Retry/restart/idempotency and partial success are covered by fixture-based tests. Standard CI makes no paid AI or live-site calls.

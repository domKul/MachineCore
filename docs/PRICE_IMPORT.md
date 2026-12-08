# MachineCore — product and price import architecture

Status: target design. Extraction is best effort; arbitrary-site support is not guaranteed.

## Extraction chain

1. Official supplier API, only if available, permitted and credentials/terms are reviewed.
2. Schema.org JSON-LD `Product` / `Offer` and related structured data.
3. Open Graph and explicit page metadata.
4. Generic bounded HTML parsing.
5. Reviewed site adapter for a demonstrated source-specific requirement.
6. Optional isolated Playwright rendering if permitted and justified.
7. User manual correction/entry in a preview step.

Each extractor implements a common interface receiving a validated fetch result and returning a normalized candidate plus field-level provenance/confidence. Site adapters are selected by normalized host and are versioned/reviewed code; never execute tenant-uploaded extraction code. Normalize before any catalog writes.

## Import lifecycle

`Pending → Processing → Successful | Partially Successful | Failed | Awaiting Manual Review`.

1. API validates URL shape and creates tenant-scoped `PriceImportJob` in PostgreSQL.
2. Queue message contains job ID and correlation ID only. Worker reloads job under tenant scope and revalidates organization/job state.
3. Safe fetch layer validates destination, redirect, response size/type/time and rate limits.
4. Extractor returns candidates and per-field provenance; supplier/domain and likely duplicates are suggested, not silently trusted.
5. Save a bounded preview and status. No unverified data is written as an approved catalog component or offer.
6. User reviews, edits, confirms or rejects. Confirmation transaction creates/updates component linkage and offer and appends a `PriceSnapshot` for a valid observation.
7. Notify UI of status; retry transient failures with bounded exponential backoff and jitter. Permanent/blocked cases become failed/manual review. Idempotency key and job state prevent duplicate offers/snapshots on task retry.

## Data model semantics

### SupplierProductOffer

One tenant-owned seller listing/source URL associated optionally with a catalog component. Stores supplier, URL/domain, seller SKU, variant, current-known-good observation pointer and cached display fields, extraction method/version, last attempted time, last successful time, availability, stale/active state. Failed refresh updates attempt/failure status only; it does not erase the last known good data.

### PriceSnapshot

Append-only observation with offer/organization, amount as Decimal, ISO 4217 currency, tax basis (`net`, `gross`, `unknown`), explicitly confirmed VAT rate or null, sales unit, availability, variant, fetched timestamp, source-reported timestamp if explicitly available, method/adapter version, source URL/domain and provenance. Corrections append a new snapshot or correction event. Store neither inferred taxes nor fabricated observation dates.

### PriceImportJob

Tenant and requester, submitted/normalized URL, domain, state, bounded attempt/error data, timestamps, preview/extraction payload with provenance, selected adapter/version and expiry. Do not store authentication material. Raw HTML is disabled by default; if later needed for debugging, require strict size limits, access controls and short retention.

## Celery and scheduling

- API persists job before enqueue; a transactional outbox is recommended if enqueue/database dual-write reliability warrants it. Initial simpler option: enqueue after commit and use a periodic recovery scan for persisted pending jobs.
- Celery tasks are idempotent and at-least-once. Lock or claim a job transactionally; enforce unique idempotency/observation behavior in PostgreSQL.
- Celery Beat publishes due refresh tasks based on tenant schedules, freshness and per-domain limits. Schedules are configurable and disabled/low-frequency by default until settings and source permissions are reviewed.
- Queue names separate ordinary jobs from browser rendering. Bound retries, concurrency, soft/hard time limits and memory. Redis loss must allow recovery from persisted pending jobs.
- Per-domain throttling and shared cooldowns prevent bursts across an organization's offers. Respect robots/terms and site-level restrictions; robots rules do not themselves grant legal permission.
- Manual refresh uses the same safeguards and quotas as scheduled refresh.

## Safety and output integrity

SSRF and Playwright controls are defined in `SECURITY.md`. Never compare prices without matching currency, tax basis and compatible unit, unless a user explicitly selects a documented normalization. Preserve source, timestamp, method and uncertainty in the review UI. Unavailable price remains empty; a failed refresh cannot supersede a valid prior snapshot.

## Status and failure mapping

- **Successful:** enough required identity/offer fields are reliable and preview is ready.
- **Partially Successful:** some fields extracted; missing/uncertain fields are explicit.
- **Awaiting Manual Review:** blocked/ambiguous page, suspected variant mismatch, CAPTCHA/login requirement, or low-confidence critical values.
- **Failed:** invalid URL, denied destination, permanent HTTP/parser error, unsupported response, or exhausted transient retries. Show safe actionable reason.

No extractor may claim complete support for arbitrary stores. Site changes can invalidate adapters. Store-specific behavior requires fixtures and regression coverage before activation.

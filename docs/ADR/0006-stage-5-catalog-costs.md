# ADR 0006: Stage 5 component catalog and costs

- **Status:** Accepted for local Stage 5 implementation
- **Date:** 2026-12-10
- **Context:** v2.0 requires an organization-private reusable component catalog, folder-specific accepted prices, exact Decimal calculations and retained price history without procurement or stock management.

## Decision

- Implement `catalog_costs` as a bounded context in the modular monolith. It owns `Component`, `FolderComponent` and append-only `PriceHistory` records; tenant-owned rows carry `organization_id`.
- Catalog edits require a company owner/admin. Active company members can read the catalog. Folder row writes call the existing folder access contract, so project assignments narrow write access.
- Copy catalog unit price, currency and tax basis to each folder row when added. Edits to the catalog never mutate existing rows. Folder price edits only affect that folder row. Each initial known price and subsequent price/currency/tax-basis change appends history in the same transaction.
- Calculate values using Python `Decimal`. Group totals by currency, tax basis and exact unit label; do not infer FX, VAT or unit conversions. Unknown prices remain `NULL` and are counted separately.
- Component product, photo and documentation references are optional HTTP/HTTPS links. The application does not fetch them. Private catalog file uploads are outside the current Stage 5 implementation and can be added if the product owner requires files attached directly to catalog components.
- Archive catalog entries and folder rows instead of deleting referenced records. Do not introduce supplier offers, purchasing, inventory or stock quantities.

## Boundaries and failure modes

`catalog_costs.application` calls organization membership/admin checks and the Project Workspace folder access contract; it does not import their ORM models. Views and serializers handle HTTP shape and primitive validation while application use cases enforce authorization and cross-record rules. A stale/foreign tenant identifier resolves only inside the active organization. Invalid URL schemes, currencies, tax bases, quantities and prices are rejected before writes. Database constraints protect a single active occurrence of a component per folder and ensure a price history row targets exactly one catalog or folder record.

## Consequences

Existing folder costs stay stable when a catalog changes. Totals can display multiple groups when currency, tax basis or unit differs. The current attachment representation is a link; private reusable catalog attachments would need an explicit follow-up design and storage lifecycle. AI-approved source values are modeled in the history enum for Stage 6, but Stage 5 exposes only manual price changes.

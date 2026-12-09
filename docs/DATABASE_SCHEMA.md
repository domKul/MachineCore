# MachineCore — PostgreSQL schema proposal

Status: conceptual ERD with the Stage 2 identity foundation and the initial Stage 3 Project Engineering models implemented. Organization, membership, invitation, email-verification, audit, project, project membership, machine node, and node template records are backed by Django migrations. Later bounded contexts remain a design baseline. Use UUID primary keys for externally referenced business records; all tenant-owned records carry `organization_id` even where ownership is derivable.

## ERD

```mermaid
erDiagram
  USER ||--o{ ORGANIZATION_MEMBERSHIP : has
  ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : contains
  ORGANIZATION ||--o{ ORGANIZATION_INVITATION : issues
  USER ||--o{ PROJECT_MEMBERSHIP : joins
  ORGANIZATION ||--o{ PROJECT : owns
  PROJECT ||--o{ PROJECT_MEMBERSHIP : grants
  PROJECT ||--o{ MACHINE_NODE : structures
  MACHINE_NODE ||--o{ MACHINE_NODE : parent_of
  COMPONENT ||--o{ ORGANIZATION_COMPONENT : referenced_by
  ORGANIZATION ||--o{ ORGANIZATION_COMPONENT : owns
  ORGANIZATION ||--o{ PROJECT_COMPONENT : owns
  PROJECT ||--o{ PROJECT_COMPONENT : contains
  MACHINE_NODE ||--o{ PROJECT_COMPONENT : placed_at
  COMPONENT ||--o{ PROJECT_COMPONENT : instance_of
  ORGANIZATION ||--o{ SUPPLIER : owns
  ORGANIZATION ||--o{ SUPPLIER_PRODUCT_OFFER : owns
  SUPPLIER ||--o{ SUPPLIER_PRODUCT_OFFER : lists
  COMPONENT ||--o{ SUPPLIER_PRODUCT_OFFER : offered_as
  SUPPLIER_PRODUCT_OFFER ||--o{ PRICE_SNAPSHOT : observed
  ORGANIZATION ||--o{ PRICE_IMPORT_JOB : requests
  USER ||--o{ PRICE_IMPORT_JOB : requested_by
  ORGANIZATION ||--o{ DOCUMENT : owns
  PROJECT ||--o{ DOCUMENT : contains
  MACHINE_NODE ||--o{ DOCUMENT : documents
  ORGANIZATION ||--o{ COST_ESTIMATE : owns
  PROJECT ||--o{ COST_ESTIMATE : estimates
  COST_ESTIMATE ||--o{ COST_ITEM : has
  SUPPLIER_PRODUCT_OFFER ||--o{ COST_ITEM : selected_offer
  PRICE_SNAPSHOT ||--o{ COST_ITEM : source_snapshot
  PROJECT ||--o{ REVISION : versions
  ORGANIZATION ||--o{ AUDIT_LOG : records
  USER ||--o{ AUDIT_LOG : actor
```

## Entity groups

### Identity and tenant

- `User`: custom Django `AbstractUser` based model, normalized unique email, active/verified state and authentication metadata.
- `Organization`: UUID, unique stable slug/identifier, display/legal information, locale/timezone/default currency and lifecycle state.
- `OrganizationMembership`: `(organization_id, user_id)` unique, role, active state, joined/deactivated timestamps.
- `OrganizationInvitation`: organization, normalized email, role, token hash, expiry, revoked/accepted timestamps, issuer. Unique active invitation policy must account for revocation/expiry.
- `ProjectMembership`: `(project_id, user_id)` unique with project-scoped role/permission overrides; organization consistency validated.
- `AuditLog`: organization, actor nullable for system actions, action, target type/id, timestamp, safe JSON metadata. Append-only application policy.

Stage 2 implementation notes: `Organization`, `OrganizationMembership`, and `OrganizationInvitation` use UUID primary keys. Membership is unique per organization/user and indexed by organization, active state, and role. Invitations store only a SHA-256 token hash and enforce one pending invitation per organization/email. `EmailVerificationToken` stores a hash and expiry. `AuditLog` blocks row updates/deletes through its model API.

Stage 3 implementation notes: projects are unique by `(organization_id, code)` and carry a version for optimistic updates. Project membership is unique by `(project_id, user_id)`. Machine nodes carry organization and project IDs; parent and target project relationships are checked in application services, and moves lock the project and reject cycles. Node templates are organization-owned validated snapshots capped at 1,000 nodes and 128 levels. Audit events record project, membership, node and template mutations.

### Projects, structure, catalog

- `Project`: organization, code, name, description, customer metadata, status, dates, budget/currency, archive state, optimistic version.
- `MachineNode` (logical `MachineModule`): organization, project, nullable parent node, kind, name, tag, quantity/unit, sort order, archive state. Parent must share tenant and project; enforce tree cycle prevention in application, with PostgreSQL closure table only if query scale requires it.
- `Component`: platform-global reference identity and shared facts; never store organization-private offers here.
- `Manufacturer`, `ComponentCategory`, `Unit`: platform-global reference lists maintained by platform staff.
- `OrganizationComponent`: tenant-specific extension/curation, optional reference component, private notes/spec overrides and HTTPS document links; unique `(organization_id, normalized_manufacturer, normalized_mpn)` when MPN exists. Manufacturer and MPN are trimmed and case-folded for identity; archived records retain their identity reservation.
- `ProjectComponent`: organization, project, node, component reference, quantity/unit, tag and project-level technical fields. Historical cost data belongs to estimate/revision snapshot, not mutable catalog.

### Procurement and pricing

- `Supplier`: organization, name, domains/contact details and lifecycle state.
- `SupplierProductOffer`: organization, supplier, optional component, source URL, seller SKU, variant, current known-good price/currency/tax basis/VAT/unit/availability, extraction method, last attempt and last successful read, stale state. Unique source identity scoped to organization and supplier.
- `PriceSnapshot`: organization, offer, decimal amount, currency, tax basis, VAT rate nullable, unit/variant/availability, fetched-at, source-reported-at nullable, method, source URL/domain, extraction confidence/provenance fields. Append-only; indexes `(offer_id, fetched_at desc)` and `(organization_id, fetched_at desc)`.
- `PriceImportJob`: organization, requester, submitted and normalized URL, domain, state, attempt count, started/completed timestamps, safe error code, extracted preview payload and expiry, adapter/method version. Tenant scoped; raw response storage is optional and must be size limited and retention controlled.
- Adapter configuration should be code/configuration under reviewed ownership, not arbitrary tenant-supplied executable code.

### Engineering and files

- `Cabinet`, `CabinetDevice`, `ElectricalSignal`, `PLCDevice`, `PneumaticDevice`: organization and project keys; machine node reference where meaningful; domain-specific tags and revisions. Avoid a universal polymorphic device table.
- `Document`: organization, optional project/node/component/disciplines links, generated storage key, original filename, media type, verified extension, size, checksum, uploader, created timestamp, lifecycle status. Enforce links belong to same organization/project.
- `Revision`: organization, project, number, author, description, status and immutable snapshot reference/payload. Unique `(project_id, revision_number)`.

### Costing

- `CostEstimate`: organization, project, revision/draft state, currency, tax assumptions, totals as Decimal, approval actor/time, immutable snapshot/version.
- `CostItem`: estimate, source project component or service, selected offer and price snapshot (nullable for manual line), quantity/unit, unit price/currency/tax basis, totals, source timestamp, supplier, manual/derived provenance. Approved estimates prohibit mutation.

## Relational safeguards

- Tenant-owned rows use non-null `organization_id` and indexes beginning with tenant id for common access paths.
- Use composite foreign keys or equivalent application/database checks so `(organization_id, project_id)` and referenced parent/component/offer relationships cannot cross tenants. Django does not model every composite FK ergonomically; decide whether to add PostgreSQL constraints using migrations.
- Unique constraints include organization scope where the value is private. Global reference rows have intentionally global uniqueness only where semantically correct.
- Use `PROTECT`/restricted deletion for financial snapshots, approved revisions, documents, and referenced catalog facts. Prefer archive/status transitions for business records.
- Stage 4 document links are metadata only; binary uploads and persistent document storage remain in Stage 8.
- Monetary values use `NUMERIC`, never floating point. Persist currency code and tax basis alongside amounts.
- Use UTC timestamps at rest; present using organization/user timezone.
- Every FK used for tenant filters, lists, and history queries needs a deliberate index review.
- Avoid one generic EAV table for all engineering data. Use typed fields/tables for critical searchable attributes; an extensible JSON attribute payload may complement these with validation/schema versioning.

## Deletion and history

User deactivation does not delete authored history. Organization/project archives block ordinary new writes but retain audit and approved snapshots. Physical erasure, where legally required, needs a reviewed retention and anonymization procedure. Price snapshots and approved estimate/revision records are immutable; retention policy and legal holds need product decisions.

# MachineCore — DDD domain model

Status: Stage 0 domain model approved on 2026-12-08. Names below are concepts unless explicitly documented as implemented Django models.

## Bounded contexts

| Context | Owns | Main language and invariants |
|---|---|---|
| Identity & Access | User identity, sessions, invitations, organization memberships, role grants, audit events | An invitation is single-use, hashed at rest, expires, and grants membership only after identity/email validation. Membership is organization scoped. |
| Organization | Organization profile, settings, active/archived state | Tenant-scoped work is accessible only through active membership and permission. |
| Project Engineering | Projects, project membership, machine hierarchy, project component placements, revisions | Each project belongs to one organization. Tree moves preserve parent/child consistency and cannot create cycles. Approved revisions are reproducible snapshots. |
| Component Catalog | Global reference components, manufacturers, categories, units, and organization-private component records | A catalog identity can be reused; project placement owns its quantity, tag, unit, and historical commercial values. Private data never leaks between organizations. |
| Procurement & Pricing | Suppliers, supplier offers, price snapshots, import jobs, schedules and extraction outcomes | Offer is distinct from component. Successful observations append immutable snapshots. A failed attempt cannot replace the last valid observation. |
| Cost Management | Estimates, estimate items, currency/VAT assumptions, budgets and margins | All money uses decimal arithmetic and explicit currency/tax basis. Approval freezes the values and provenance used. |
| Engineering Disciplines | Electrical cabinets/devices/signals, PLC/I/O and pneumatic devices | Discipline records attach to a project and relevant machine node, use domain-specific identifiers, and follow revision policy. |
| Documentation | Document metadata, storage keys, links to domain records, access checks | Storage key is generated server side. Download always resolves through organization/project permission checks. |
| Reporting & Export | Read models, report generation requests and export files | Reports respect active tenant context and permission scope; exported artifacts are treated as documents with access control. |

AuditLog is a cross-cutting append-only record, owned by Identity & Access/platform security infrastructure. It records actor, organization, action, target type/id, timestamp, and safe metadata; it must not copy secrets or unnecessary personal data.

## Aggregates and ownership

- **Organization** aggregate: organization profile/settings and lifecycle. Membership records are managed by Identity & Access; organization deletion is not a casual cascade.
- **Invitation** aggregate: token hash, normalized email, organization, role grant, expiry, revoked/accepted timestamps, issuer. Acceptance is transactional and idempotent only for the already accepted identity; token reuse by another identity is rejected.
- **Project** aggregate: project status and membership boundary. Machine hierarchy may be a separate aggregate within Project Engineering for bounded edits and large trees. A node has one project, one parent at most, and a stable identity; changing parent validates no cycle and same-project ownership.
- **Component** aggregate: global reference or organization-owned extension. Catalog facts are not mixed with project quantities or historical quote snapshots.
- Global reference manufacturers, categories, units, and components are managed by platform staff in Django admin. Organization components may reference a global component while keeping private notes and HTTPS documentation links in the owning organization.
- **Supplier Offer** aggregate: organization-owned source URL, supplier, component association, latest known good values, extraction metadata, and offer status. Only a verified successful refresh may change its current observation pointer.
- **PriceSnapshot**: immutable append-only observation with observed values, fetch timestamp, source-reported timestamp when available, extraction method, and provenance. Corrections create a new record or an explicit correction event; never rewrite history silently.
- **PriceImportJob** aggregate: organization, requester, normalized URL/domain, state, attempt count, safe result fields, and lifecycle timestamps. Job execution is at-least-once; handlers must be idempotent and final approval is a separate user action.
- **CostEstimate** aggregate: draft lines may be edited; approved snapshot is immutable and records currency/tax assumptions, selected offer/snapshot, quantities, and totals.
- **Revision** aggregate: immutable snapshot of the project state designated for that revision, author, timestamp, description, approval state and comparison reference.
- **Document** aggregate: metadata, generated storage key, checksum, size/type, owner context and links. Binary lifecycle is coordinated with, but not embedded in, database rows.

## Value objects

`Money(amount: Decimal, currency: ISO4217)`, `TaxBasis(net|gross|unknown)`, `VatRate(Decimal | unknown)`, `Quantity(Decimal, unit)`, `ManufacturerPartNumber`, `SupplierSku`, `NormalizedUrl`, `ExtractionMethod`, `PriceObservation`, `RevisionNumber`, `StorageKey`, and `OrganizationId` / `ProjectId` are candidates. Validate at boundaries; do not add wrappers where they obscure simple CRUD without enforcing a rule.

Money comparison requires the same currency, tax basis, and compatible sales unit, or an explicit normalization/conversion record. No implicit FX rate, VAT inference, or unit conversion is allowed.

## Domain events (candidate)

`InvitationCreated`, `InvitationAccepted`, `MembershipDeactivated`, `ProjectCreated`, `MachineNodeMoved`, `RevisionApproved`, `PriceImportRequested`, `PriceImportCompleted`, `SupplierOfferRefreshed`, `CostEstimateApproved`, `DocumentStored`. Events initially coordinate internal work and audit; they do not imply an event-sourced architecture.

## Context mapping and dependencies

```mermaid
flowchart LR
  IAM[Identity & Access]
  ORG[Organization]
  PROJECT[Project Engineering]
  CATALOG[Component Catalog]
  PRICING[Procurement & Pricing]
  COST[Cost Management]
  DISC[Engineering Disciplines]
  DOC[Documentation]
  REPORT[Reporting & Export]
  IAM --> ORG
  IAM --> PROJECT
  ORG --> PROJECT
  ORG --> CATALOG
  ORG --> PRICING
  PROJECT --> CATALOG
  PROJECT --> DISC
  PROJECT --> DOC
  CATALOG --> PRICING
  PRICING --> COST
  PROJECT --> COST
  DISC --> COST
  COST --> REPORT
  PRICING --> REPORT
  PROJECT --> REPORT
  DOC --> REPORT
```

Arrows show permitted use of published identifiers/read interfaces, not direct permission to import private ORM models. Identity/tenant authorization is enforced at API and application boundaries; domain modules still validate ownership in critical commands.

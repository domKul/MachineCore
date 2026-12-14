# MachineCore — PostgreSQL ERD proposal for v2.0

Status: conceptual v2.0 Stage 0 schema approved on 2026-12-09; this is not a migration plan. Tenant-owned rows carry `organization_id`, including rows whose tenant could otherwise be inferred. Use UUIDs for external business identifiers and UTC timestamps at rest.

## ERD

```mermaid
erDiagram
  USER ||--o{ ORGANIZATION_MEMBERSHIP : member
  ORGANIZATION ||--o{ ORGANIZATION_MEMBERSHIP : has
  ORGANIZATION ||--o{ ORGANIZATION_INVITATION : invites
  USER ||--o{ PROJECT_MEMBERSHIP : joins
  ORGANIZATION ||--o{ PROJECT : owns
  PROJECT ||--o{ PROJECT_MEMBERSHIP : grants
  PROJECT ||--o{ FOLDER : contains
  PROJECT ||--o{ MAP_NODE_POSITION : lays_out
  FOLDER ||--o{ TASK : contains
  TASK ||--o{ CHECKLIST_ITEM : checks
  TASK ||--o{ FILE_ATTACHMENT : attaches
  ORGANIZATION ||--o{ COMPONENT : catalogs
  FOLDER ||--o{ FOLDER_COMPONENT : uses
  COMPONENT ||--o{ FOLDER_COMPONENT : selected
  FOLDER_COMPONENT ||--o{ PRICE_HISTORY : records
  FOLDER ||--o{ PRICE_UPDATE_JOB : requests
  PRICE_UPDATE_JOB ||--o{ PRICE_UPDATE_RESULT : produces
  FOLDER_COMPONENT ||--o{ PRICE_UPDATE_RESULT : proposes_for
  FOLDER ||--o{ FILE_ASSET : stores
  FILE_ASSET ||--o{ FILE_ATTACHMENT : attached
  FOLDER ||--o{ NOTE : contains
  FOLDER ||--o{ LINK : contains
  USER ||--o{ USER_PREFERENCE : configures
  ORGANIZATION ||--o{ AUDIT_LOG : records
  USER ||--o{ AUDIT_LOG : acts
```

## Entity groups

### Accounts and organizations

- **User**: custom Django user from the first migration; normalized unique email, active/verified state and auth metadata.
- **Organization**: name, stable identifier, locale/timezone/default currency and active/archive state.
- **OrganizationMembership**: `(organization_id, user_id)` unique, role, active state and joined/deactivated timestamps.
- **OrganizationInvitation**: normalized email, organization, role, token hash, expiry, revoked/accepted timestamps and issuer. Define uniqueness for active invitations without blocking a later invite after expiry or revocation.
- **ProjectMembership**: project, user and optional narrower project role; organization consistency is checked against project and membership.
- **AuditLog**: organization, actor nullable for system actions, action, target type/id, timestamp and redacted JSON metadata. Append-only at the application boundary.
- **UserPreference**: user-scoped presentation preferences such as theme and locale. No tenant or permission authority.

### Project workspace

- **Project**: organization, name, description, active/archive state, author, timestamps and optimistic version if concurrent edits need it. Do not include machine hierarchy or revision state.
- **Folder**: organization, project, optional parent folder, name, description, selected palette color, sort order, archive state, author and timestamps. The parent must belong to the same project and recursive parent traversal must remain acyclic. Names are unique case-insensitively after trimming outer whitespace within a project, across all hierarchy levels and archive states. A nullable self-reference keeps existing flat rows as root folders.
- **MapNodePosition**: organization, project, node kind (`project`/`folder`), node ID and coordinates. Unique `(project_id, node_kind, node_id)`; folder nodes must be active and belong to that project. Position belongs to the project-wide shared map.
- **Task**: organization, project, folder, title, optional description, completion/active state, author and timestamps. Keep project ID for tenant-aware referential constraints/querying.
- **ChecklistItem**: organization, project, folder, task, text, completion and ordering. Checklist items never count as tasks for progress.

### Catalog and costs

- **Component**: organization-private name, optional manufacturer/MPN, description, optional default price, currency, tax basis, supplier display text and optional public product URL. Unknown price is `NULL`, never zero. No global catalog, supplier or offer system in the MVP.
- **FolderComponent**: organization, project, folder, component, Decimal quantity, unit, accepted project unit price (nullable), currency, tax basis and optional item URL. Copy default catalog price at creation so later catalog changes do not mutate this row.
- **PriceHistory**: organization, exactly one target (catalog component or folder component), old/new amount, old/new currency and tax basis, source (`manual`/`ai_approved`), source URL when applicable, timestamp and actor. Append-only; a correction adds history. Catalog price history is separate from project price snapshots.

### Manual price AI

- **PriceUpdateJob**: organization, project, folder, requester, state, idempotency key and lifecycle timestamps. PostgreSQL stores durable state; a queue message carries only job ID and correlation ID.
- **PriceUpdateResult**: organization, job, folder component, captured price version, candidate amount/currency/tax basis/unit, product identity fields, public source URL, observed time, confidence/uncertainty, safe status/error and bounded provenance. Results do not update prices until explicitly approved.

### Files, notes and links

- **FileAsset**: organization, project, folder, server-generated opaque storage key, original filename, description, declared/detected MIME, size, SHA-256, uploader, timestamps and lifecycle state. Active listing indexes use organization/folder/state.
- **FileAttachment**: organization, file asset and task. The use case enforces that file, task, folder and project belong to the same organization and that the attachment folder matches the task folder.
- **Note**: organization, project, folder, title, plain-text content, author and timestamps. Render as escaped text; never as executable markup.
- **Link**: organization, project, folder, title/description and HTTP/HTTPS URL. A link is data and does not trigger a server-side fetch.

## Relational safeguards

- Tenant rows have non-null `organization_id`, tenant-prefixed indexes and organization-scoped uniqueness where applicable.
- Validate `(organization_id, project_id)`, `(project_id, folder_id)`, task/folder, component/folder, file/task and AI job/item relations. Use composite foreign keys where practical; otherwise enforce the relation in application services and targeted DB constraints.
- Use `PROTECT` or restricted deletion for audit, history and referenced file records. Prefer archive state for projects/folders/components. Retention and irreversible erasure require a documented procedure.
- Money uses PostgreSQL `NUMERIC` and explicit currency/tax basis; quantity uses `NUMERIC` with an explicit unit. No float columns for business calculations.
- Never store editable percentage progress. Calculate progress from active task rows; consider a cache only after measurement, with explicit invalidation and no authority over the source records.
- Review indexes for tenant-scoped listing, project/folder ordering, active-task progress, component lookup, map reads, price history and job recovery.

## Transaction boundaries and data lifecycle

- Create project and initial folders atomically.
- Task completion, folder archival and project progress read from one consistent PostgreSQL state.
- Approving an AI/manual price update locks or version-checks the target row and appends `PriceHistory` in the same transaction.
- Upload writes bytes to a temporary generated key before committing final metadata; cleanup/reconciliation handles interrupted uploads and missing files.
- Approved price history and audit events are immutable. User deactivation preserves authored records. Organization archival blocks ordinary writes but retains records under the approved retention policy.

Exact file quotas, retention, soft-delete windows and legal erasure behavior remain product/operations decisions before production.

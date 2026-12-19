# MachineCore — DDD model for v2.0

**Aktualny zakres:** funkcje AI są odłożone zgodnie z ADR 0021. Opisy AI poniżej zachowano jako wcześniejszą propozycję.

Status: Stage 0 DDD model approved on 2026-12-09. Names describe domain ownership, not a requirement for a heavyweight framework or one Python package per noun.

## Bounded contexts

| Context | Owns | Core rules |
|---|---|---|
| **Accounts & Organizations** | User identity, organizations, memberships, invitations, organization roles, preferences and audit events | Public signup is disabled. Membership and invitation are organization scoped. A verified, active membership is required for tenant work. |
| **Project Workspace** | Projects, project memberships, recursive folders, tasks, checklist items and shared map positions | A project belongs to one organization. Folders form an acyclic tree within one project. Progress is derived from active tasks. Map positions belong to the shared project layout. |
| **Catalog & Costs** | Organization-private catalog components, warehouse counts and movements, folder component rows and price history | Catalog data is reusable; each folder row owns its quantity and accepted project price. Catalog changes do not silently alter existing folder prices. |
| **Files & Notes** | Folder file metadata, task attachments, notes and links | Physical files use server-generated private keys. Every read, write, move and download is authorized through the owning organization/project/folder. |
| **Price AI** | Manual price-update jobs and per-item proposals | Jobs target one folder and start only on a user action. AI proposes; the backend validates and the user approves before price/history writes. |

Audit is a cross-cutting append-only capability. Accounts & Organizations owns actor and organization identity; each context calls a narrow audit interface for significant actions. Do not copy secrets, page bodies or unnecessary personal data into audit metadata.

## Context map and permitted dependencies

```mermaid
flowchart LR
  ACC[Accounts & Organizations]
  PRJ[Project Workspace]
  CAT[Catalog & Costs]
  FILES[Files & Notes]
  AI[Price AI]
  ACC -->|identity and authorization contract| PRJ
  ACC -->|identity and authorization contract| CAT
  ACC -->|identity and authorization contract| FILES
  ACC -->|identity and authorization contract| AI
  PRJ -->|project/folder identifiers and access check| CAT
  PRJ -->|project/folder/task identifiers and access check| FILES
  PRJ -->|selected folder scope| AI
  CAT -->|folder item and price proposal contract| AI
```

Arrows grant access to published interfaces and stable IDs, not permission to import private Django models. Keep import direction acyclic. In particular, AI cannot call catalog write operations; only the approval use case can write an accepted proposal.

## Aggregates and invariants

- **Organization**: organization profile, private logo and lifecycle. Platform administrators archive, restore or permanently delete companies. Archive retains tenant data and audit history. Permanent deletion removes tenant records and private storage through the controlled process in ADR 0012. Membership management is a separate use case.
- **Invitation**: normalized email, organization, proposed role, token hash, expiry, issuer and accepted/revoked state. Acceptance validates email, state and expiry transactionally; a token is single use.
- **Project**: organization, name, description, active/archive state and author. Project-level membership can narrow organization access. Creating a project with initial folders is one transaction.
- **Folder**: project, optional parent folder in the same project, user-supplied name and description, ordering and active/archive state. Names are unique case-insensitively across the entire project tree, including archived folders. Folder ancestry is acyclic; archiving a folder archives its entire subtree and excludes those folders and tasks from progress.
- **Task**: folder, title, optional description, completion state, author and timestamps. Only active tasks contribute to progress; checklist items are not separate tasks.
- **MapPosition**: project and node identity (project or active folder) with coordinates. One shared layout per project. Position changes require edit permission and never create arbitrary edges; an edge joins each folder to its parent folder or the project.
- **Component**: organization-owned catalog item; name, optional manufacturer/MPN, description, default price and provenance. Missing price is distinct from zero. Its generated ten digit warehouse number is immutable and globally unique. Its stock count is an integer in pieces, separate from project quantities.
- **StockMovement**: organization and component, signed change, previous and new counts, actor and request ID. A transaction locks the active organization and component, prevents negative stock, and records the movement and audit event. Repeating the same request ID for a component does not apply the change twice. Company administrators manage stock. Warehouse audit reports read these movements in the active company. Inventory and QR reports read the company catalog, including archived parts marked as such.
- Component creation accepts an initial whole-piece stock count. A positive opening count records a stock movement in the same transaction.
- Permanent component deletion removes its price and stock history and archived folder rows. Active folder rows block deletion. The company audit retains the deletion event. See ADR 0017.
- **FolderComponent**: folder, component, quantity/unit, accepted project price, currency/tax basis and optional item URL. Catalog price is copied as a default at creation, not referenced as a live value.
- A folder row may explicitly draw whole pieces from stock. Its source is immutable. Quantity edits adjust stock and removal returns the pieces, with a recorded movement. Project-folder write authorization and organization scoping apply to these changes. See ADR 0016.
- **PriceHistory**: append-only record targeting either a catalog component or folder component, with previous/new price, currency, tax basis, source, timestamp and actor. Every explicit catalog or folder price change creates a row; archive and non-price edits do not.
- **PriceUpdateJob**: organization, folder, requester, state, idempotency key and lifecycle timestamps. Job processing reloads its scope and revalidates authorization.
- **PriceUpdateResult**: one result per folder item, proposal fields, source URL, observed time, confidence/uncertainty, safe error status and captured price version. It is not a price write.
- **FileAsset**: organization, folder, generated storage key, original filename, declared/detected type, size, checksum, uploader and lifecycle state. File metadata and bytes have a reconciled lifecycle.
- **FileAttachment**: links an authorized file to a task in the same folder and organization.
- **Note / Link**: folder-owned text or URL metadata. User text and URLs are rendered safely; URL links do not trigger server fetches by default.
- **UserPreference**: user-scoped locale/theme preference. Persistence follows explicit product UI choices; it does not contain authorization state.
- **AuditLog**: organization, actor (nullable for system actions), action, target type/id, timestamp and redacted metadata; application writes are append-only.

The Project, Folder and Task boundaries are kept small enough to avoid a giant aggregate. Cross-record operations such as project creation with folders use application transactions and validate the whole request before commit.

## Value objects

Use only where validation or behavior is useful: `Money(Decimal, currency, tax_basis)`, `Quantity(Decimal, unit)`, normalized email, organization/project/folder IDs, `StorageKey`, `PriceVersion`, `MapCoordinate`, and validated product URL. Avoid wrappers that only rename primitive fields.

Money totals can be combined only when currency and tax basis are compatible; quantity-times-unit-price values also require a compatible unit, and the current catalog totals do not combine rows across units. No implicit FX, VAT inference or unit conversion. Progress is `completed active tasks / all active tasks`; a folder with no active tasks displays 0% and “Brak zadań”. Backend calculation is authoritative; round only for presentation.

## Application use cases

Examples of workflows that belong in application services:

- `CreateProjectWithFolders`: authorize organization/project capability, validate all folder names, save project and initial folders atomically, create initial map positions, append audit event.
- `ArchiveFolder`: authorize, archive folder, exclude active tasks from project progress, remove its node from the active map response.
- `MoveFileToFolder`: authorize source and destination within the same organization, move metadata/ownership under one transaction, coordinate physical key move with compensating cleanup.
- `RequestFolderPriceUpdate`: authorize edit access, create one durable job for the selected folder, snapshot current item price versions, enqueue if worker mode is enabled.
- `ApprovePriceProposal`: reauthorize, validate result/item/folder and price version, validate Decimal/currency/tax/unit, then atomically update price and append history.

Simple reads and CRUD can use scoped Django queries directly where no cross-record invariant exists. Avoid introducing generic command buses, event sourcing or repository layers without a concrete need.

## Django packaging proposal

Keep the custom auth model in the existing `users` app, then add bounded-context apps as stages arrive: `organizations`, `project_workspace`, `catalog_costs`, `files_notes`, and `price_ai`. A context may have `api/`, `application/`, `domain/` and `infrastructure/` packages only when the code volume or invariants justify the split. HTTP views and serializers stay at the edge. Migrations and ORM models are owned by their context. Dependency checks should prevent private cross-app imports as the number of contexts grows.

## Domain events

Internal events may support audit or decoupled notifications: `InvitationAccepted`, `ProjectCreated`, `FolderArchived`, `TaskCompleted`, `PriceUpdateRequested`, `PriceProposalApproved`, `FileStored`. They do not imply event sourcing or a distributed event bus. Use an outbox only if measured delivery reliability needs justify it.

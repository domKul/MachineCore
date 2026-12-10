# MachineCore — implementation stages and acceptance criteria

Plan for `MEMS_MASTER_SPECIFICATION_v2.0.md`. Use one dedicated branch per stage and update its owning docs. Stage 0 architecture is approved and Stage 1 technical foundation is complete.

## Stage 0 — Architecture and UX (approved)

Prepare C4 diagrams, PostgreSQL ERD, pragmatic DDD context map and dependency rules, organization/project permission model, navigation/map UX, project/folder creation flow, file lifecycle, manual price AI threat model, test strategy, repository docs, deployment and backup/recovery plan. Record decisions, alternatives, risks and items requiring approval.

**Acceptance:** v2.0 architecture and UX are documented coherently, open decisions are visible, and the product owner explicitly approves the baseline before business feature work.

**Delivery:** approved by the product owner on 2026-12-09. Review package and DDD proposal are on `codex/stage-0-v2-architecture`; remaining operational choices are gated before their relevant stages.

## Stage 1 — Technical foundation (complete)

Repository, Next.js frontend, Django backend, custom user model before first migration, PostgreSQL, Docker Compose, CI baseline, health checks and structured logging.

**Acceptance:** documented local setup; pinned compatible dependencies; migrations apply on PostgreSQL; frontend/backend images build; secrets/runtime data stay out of Git; CI runs on task pushes and pull requests to `main`; no production deployment configured by default.

**Delivery:** completed on `codex/stage-1-v2-foundation`. Local backend/frontend images built; initial Django migrations applied to a fresh isolated PostgreSQL; GitHub CI passed backend checks/tests, frontend lint/typecheck/build, Compose validation and Docker builds. Protect `main` and require these checks through repository settings; that setting was not verifiable through the available GitHub integration.

## Stage 2 — Accounts and organizations

Email/password login, email confirmation, reset/change password, invitations, organization switching, roles and tenant isolation.

**Acceptance:** public signup remains disabled; invitations are one-time, hashed, expiring and revocable; server authorization prevents cross-organization reads/writes; the approved role matrix is implemented and tested.

**Delivery:** completed on `codex/stage-2-accounts-organizations`. Django session/CSRF authentication, verified email and password flows, organization switching, roles, membership management and invitation lifecycle are implemented. Platform administrators provision a company by inviting its owner and receive no company membership by default. Backend tests cover invitation hashing/single-use, email verification, owner-role protections, platform provisioning isolation and cross-tenant access.

**Deployment administration follow-up:** ADR 0009 updates the platform administrator to explicit cross-organization administration without synthetic memberships. A bootstrap command creates the first platform administrator; admin-created company users receive a temporary password and are API-limited until they change it.

## Stage 3 — Projects, folders, tasks and map

Create projects with any number of user-named folders, folder task lists, project navigation and React Flow map. Calculate progress from active tasks and persist shared map positions in PostgreSQL.

**Acceptance:** project/folder creation is atomic and works end to end; progress follows v2.0 formulas including empty and archived folders; map positions survive a new session; tenant and project authorization are enforced.

**Delivery:** completed on `codex/stage-3-project-workspace`. Projects, initial and later folders, atomic creation, archive/restore and ordering, task create/edit/complete/archive/delete, weighted progress and the shared React Flow map are implemented. All company members can read company projects; company managers have broad write access; assigned project managers/editors have role-scoped writes. API tests cover atomic creation, progress and archive rules, tenant isolation, project role scope and persisted map positions. Lint, typecheck, backend checks and production frontend build passed.

## Stage 4 — Files, notes and links

Private persistent file storage, metadata, authorized upload/download/preview, folder notes and links.

**Acceptance:** supported formats preview safely; other formats download as attachments; file access is tenant-scoped; storage survives container rebuild; quotas, failure cleanup and backup behavior are documented.

**Delivery:** completed on `codex/stage-4-files-notes-links`. The `files_notes` context provides private volume-backed uploads, metadata, scoped previews/downloads, same-company moves, same-folder task attachments, plain-text notes and HTTP/HTTPS links. Local limits are configurable test defaults; deletion is soft until production retention is approved. Backend tests verify tenant/role scope, metadata failure cleanup and volume persistence across recreated containers. Ruff, 20 backend tests, Django/migration checks, frontend lint/typecheck, Compose validation and frontend/backend Docker builds passed. Production storage, retention, malware scanning and backups remain gated for the final operational stage.

## Stage 5 — Component catalog and costs

Organization-private reusable components, folder component rows, project-specific prices, Decimal calculations and price history.

**Acceptance:** catalog price edits do not change existing project prices; incomparable currencies, tax bases and units are not silently combined; history is retained; no offers, purchasing or stock management are introduced.

**Delivery:** organization-private reusable components and folder-specific component rows are implemented in `catalog_costs`. Catalog prices are copied into folder snapshots; catalog and folder price edits append immutable history. Totals remain grouped by currency and tax basis, with unpriced rows counted separately. Catalog reads are available to company members; catalog writes require owner/admin role, while folder rows use project access permissions. Product, photo and documentation references are validated HTTP/HTTPS links and are never fetched by the server; private component file uploads remain a follow-up if required by the product owner.

## Stage 6 — Manual price AI

On-demand price proposals for linked items in the selected folder, with user review and explicit approval. Use an isolated worker only if needed; no scheduled updates.

**Acceptance:** SSRF/prompt-injection controls are tested; the model cannot write data directly; backend revalidates tenant, folder and price version; failures preserve existing prices; approval is required before changes are saved.

## Stage 7 — Production readiness

E2E/security review, encrypted offsite backups, restore drills, VPS deployment, HTTPS, monitoring and administrator instructions.

**Acceptance:** controlled migration and rollback are rehearsed; backup restore is demonstrated; RPO/RTO are measured; secrets, ports, storage and monitoring are reviewed; production is deployed only from an approved version.

## Scope control

The v2.0 specification supersedes v1.2. Supplier offers, scheduled price imports, machine hierarchies, engineering discipline modules, BOM, formal revisions and reporting are not MVP contexts. Do not extend or restore them unless a later approved product decision requires them. Preserve tenant boundaries and existing data; any removal or migration of legacy business functionality requires its own planned stage and review.

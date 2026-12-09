# MachineCore — implementation stages and acceptance criteria

This plan follows `MEMS_MASTER_SPECIFICATION_v2.0.md`. Work is delivered one stage per dedicated branch. The current task is Stage 1; product features and legacy contexts are not part of this stage.

## Stage 0 — Architecture and UX

Define the C4 diagrams, ERD, module boundaries, tenant and access model, project/folder flows, UI map, file storage, manual price AI security, test strategy, deployment and backup plans. The architecture baseline in `docs/ARCHITECTURE_REVIEW.md` was approved against v1.2; review it against v2.0 before product feature stages.

**Acceptance:** v2.0 architecture and UX decisions are documented, alternatives and open decisions are visible, and the product owner approves the baseline before business feature implementation.

## Stage 1 — Technical foundation

Repository, Next.js frontend, Django backend, custom user model before the first migration, PostgreSQL, Docker Compose, CI baseline, health checks and structured logging.

**Acceptance:** a clean local setup follows the README; dependencies are pinned and compatible; migrations apply on PostgreSQL; frontend and backend images build; secrets and runtime data are absent from Git; CI runs on pull requests to the protected branch; no production deployment is configured by default.

**Delivery status:** technical foundation exists on `foundation/stage-1`. This v2.0 task reconciles contributor and setup documentation with the new specification. Acceptance remains open until the v2.0 setup and required checks are reviewed.

## Stage 2 — Accounts and organizations

Email/password login, email confirmation, password reset/change, invitations, organization switching, roles and tenant isolation.

**Acceptance:** public signup remains disabled; invitations are one-time, hashed, expiring and revocable; server-side authorization prevents cross-organization reads and writes; the role matrix is implemented and tested.

## Stage 3 — Projects, folders, tasks and map

Create projects with any number of user-named folders, folder task lists, project navigation and a React Flow map. Calculate progress from active tasks and persist shared map positions in PostgreSQL.

**Acceptance:** project/folder creation works end to end; progress follows v2.0 formulas including empty and archived folders; map positions survive a new session; tenant and project authorization are enforced.

## Stage 4 — Files, notes and links

Private persistent file storage, metadata, authorized upload/download/preview, folder notes and links.

**Acceptance:** supported formats preview safely; other formats download as attachments; file access is tenant-scoped; storage survives container rebuilds; quotas, failure cleanup and backup behavior are documented.

## Stage 5 — Component catalog and costs

Organization-private reusable components, folder component rows, project-specific prices, Decimal calculations and price history.

**Acceptance:** catalog price edits do not change existing project prices; incomparable currencies, tax bases and units are not silently combined; history is retained; no offers, purchasing or stock management are introduced.

## Stage 6 — Manual price AI

On-demand price proposals for linked items in the selected folder, with user review and explicit approval. Use an isolated worker only if needed; no scheduled updates.

**Acceptance:** SSRF and prompt-injection controls are tested; the model cannot write data directly; backend revalidates tenant, folder and price version; failures preserve existing prices; approval is required before changes are saved.

## Stage 7 — Production readiness

E2E and security review, encrypted offsite backups, restore drills, VPS deployment, HTTPS, monitoring and administrator instructions.

**Acceptance:** controlled migration and rollback are rehearsed; backup restore is demonstrated; RPO/RTO are measured; secrets, ports, storage and monitoring are reviewed; production is deployed only from an approved version.

## Scope control

The v2.0 specification supersedes v1.2. Existing documents that describe supplier offers, scheduled price imports, machinery trees or other removed functionality are historical until reconciled. Do not extend or restore those modules as part of Stages 1–6 unless v2.0 or a later approved decision requires them. Preserve tenant boundaries and existing data; any removal or migration of legacy business functionality requires its own planned stage and review.

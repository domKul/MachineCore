# MachineCore — implementation stages and acceptance criteria

Plan derived from `MEMS_MASTER_SPECIFICATION_v1.2.md`. The Stage 0 architecture baseline was approved by the product owner on 2026-12-08 after technical review; approved choices and deferred operational parameters are recorded in `docs/ARCHITECTURE_REVIEW.md`. Stage 1, Stage 2 and Stage 3 are implemented. Each implementation task uses a separate branch, focused commit, applicable checks and updated docs.

## Stage 0 — Architecture and documentation (approved)

Deliver C4 context/container diagrams, conceptual PostgreSQL ERD, DDD model and context boundaries, tenant/access/session model, price import and SSRF design, repository and operations plans, contributor instructions and acceptance sequence.

**Acceptance:** all requested architecture documents exist; key choices include rationale and alternatives; deferred operational parameters are named; architecture has been reviewed and approved. Stage 1 and Stage 2 predate that approval; Stage 3 implementation and acceptance followed it. Remaining operational parameters are gated before their relevant implementation or production deployment, as documented in the review checklist.

## Stage 1 — Technical foundation

Repository layout, Next.js frontend, Django backend, custom user model before first migration, PostgreSQL, Docker Compose, CI baseline, health checks and structured logging.

**Acceptance:** clean local setup from documentation; pinned compatible dependencies; migrations apply on PostgreSQL; frontend/backend images build; secrets absent from Git; CI checks the protected branch; no production deployment configured by default.

## Stage 2 — Organizations and identity (implemented)

Organization, User, membership, invitations, login/session, roles/permissions, audit and tenant isolation.

**Acceptance:** public signup disabled; invite token hashed, single use, expiring/revocable; email identity enforced; active org switch is server validated; API/file/job tenant boundary tests cover two organizations; roles enforced in backend.

**Delivery:** implemented on `identity/stage-2`. Backend tests exercise verified-email login, two-organization authorization boundaries, invite hashing/acceptance/revocation, last-owner protection, audit append-only behavior and the absence of public signup. Tenant authorization for project records, files, and background jobs is added alongside those later stages.

## Stage 3 — Projects and machine structure (implemented; acceptance checks passed)

Organization-scoped projects, project members, status/archive, hierarchical nodes, moves and reusable templates.

**Acceptance:** project belongs to exactly one organization; tree cannot cycle or cross projects; change history/audit exists; authorization and structure integrity checks pass.

**Delivery:** project and project membership models/API, optimistic project updates and archival, machine node creation/edit/move/subtree archival, organization-owned structural templates, and audit events are implemented on `codex/stage-3-projects`. The Polish UI supports project creation, metadata editing, assignments, machine tree changes and templates. Nine dedicated PostgreSQL API tests cover authorization, tenant scope, tree integrity/concurrent moves, archival, templates and transaction rollback. The full backend suite, Django checks, migration drift check, Ruff, frontend typecheck and ESLint pass. The local live UI was opened and verified in a browser. Stage 3 acceptance is complete.

## Stage 4 — Component catalog (implemented; acceptance checks passed)

Global reference and organization-private components, manufacturers, categories, units, parameters and component documents.

**Acceptance:** private data remains tenant scoped; duplicate identity policy is explicit; component reuse does not merge project quantities or historical project data.

**Delivery:** a dedicated `component_catalog` context, organization-scoped catalog API, platform-managed global reference data, private catalog UI with search/create/edit/archive, normalized manufacturer/MPN uniqueness, audit events and validated HTTPS document-link metadata are implemented on `codex/stage-4-component-catalog`. Duplicate identity applies only when both manufacturer and MPN are present; archived records retain their identity reservation. Migration `component_catalog.0002_remove_organizationcomponent_uniq_org_catalog_manufacturer_mpn_and_more` was applied to local PostgreSQL. Shared-reference reuse and separate tenant extensions are covered by API tests; the catalog owns no project quantities or historical cost data. All 26 backend tests, Django checks, migration drift check, Ruff, frontend ESLint/typecheck and production frontend build passed. Local frontend home/catalog and backend readiness smoke checks returned HTTP 200. Binary document storage remains in Stage 8. Stage 4 acceptance is complete.

## Stage 5 — Suppliers and price import

Suppliers, offers, import jobs, layered extraction, review/approval UI, snapshots, manual refresh/schedules, Celery/Beat and SSRF controls.

**Acceptance:** every URL is validated at connection and redirect; internal destinations blocked; retries idempotent; failures preserve last good price; uncertain values are visibly uncertain; approval required before catalog write; fixture-based extractor and tenant security checks pass; no CAPTCHA/auth bypass.

## Stage 6 — BOM and cost management

BOM queries/export, Decimal costing, estimates, budget, VAT/currency and approved historical snapshots.

**Acceptance:** critical calculations have tests; incomparable currency/tax/unit values are not silently combined; approved estimate is reproducible and unchanged by price refresh; exports enforce tenant/project access.

## Stage 7 — Electrical and automation

Cabinets/devices, tags, PLC/HMI, I/O, signals, drives, networks, files and BOM links.

**Acceptance:** discipline-specific identities and ownership are validated; records link to project/revision; tenant authorization applies to every endpoint/export.

## Stage 8 — Pneumatics and documentation

Pneumatic devices/schematics and private persistent file storage for PDFs, CAD and office files.

**Acceptance:** upload validation, generated paths, quotas and authorization checked; files survive container rebuild; reconciliation/backup documented; download cannot cross tenant scope.

## Stage 9 — Revisions and reporting

Revision approval/comparison/restore semantics, audit views and reporting.

**Acceptance:** approved revision state is immutable and restorable; reports/export apply permission and snapshot rules; significant changes auditable.

## Stage 10 — Production readiness

Security review, backup/restore drills, Hostinger deployment, TLS, monitoring, operational runbooks and admin docs.

**Acceptance:** required CI checks pass; backup copies are encrypted and offsite; restore is demonstrated; RPO/RTO measured and documented; ports/secrets/volumes reviewed; HTTPS and monitoring active; controlled migration and rollback procedure rehearsed.

## Review gate and unresolved choices

Before additional business feature work: review the architecture checklist in `docs/ARCHITECTURE_REVIEW.md` and approve or revise the proposed session model, role matrix, RLS decision, file retention/limits, mail provider, cost/VAT policy, revision snapshot strategy, backup RPO/RTO and anticipated tenant/volume scale. Approval is required by the master specification; architecture work does not constitute that approval.

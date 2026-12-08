# Project Engineering — Stage 3 implementation

Status: implemented on `codex/stage-3-projects`; Stage 3 acceptance checks passed on 2026-12-08.

## Ownership and dependencies

This context owns `Project`, `ProjectMembership`, `MachineNode`, and organization-owned `NodeTemplate`. It depends on organization membership for verified tenant context and on the audit service for append-only change records. It does not own component catalog facts, file bytes, cost calculations, or revision snapshots.

## Tenant and project access

Every project and machine node stores an organization ID. Requests use the active organization resolved from the authenticated session; the organization URL must match that context. Project and node lookups are scoped by both organization and project. A member can see a project only through an active project membership unless their organization role is Owner, Admin, or Project Manager. Project Manager project roles can edit project metadata and manage assignments; Project Manager and Engineer project roles can edit the machine structure; Viewer is read-only. Only an organization Project Manager, Admin, or Owner can grant the project Manager role, and its recipient must also hold the organization Project Manager role. A project always starts with its creator as an active Project Manager.

Templates belong to one organization and can be listed or applied only from that same active organization. Applying a template creates fresh node records; it never shares mutable project nodes.

## Invariants and failure behavior

- Project code is unique within one organization and normalized to uppercase.
- Project edits require the current version. A stale version returns HTTP 409 and asks the client to reload.
- Budgets use decimal amounts with an explicit three-letter currency. Negative budgets and invalid date ranges are rejected.
- A machine is a root node. Assemblies, subassemblies, and components must follow the defined parent kinds; subassemblies can nest to arbitrary depth.
- Parent and moved node must belong to the same active project. A move locks the project and rejects self-parenting and cycles.
- Archiving a structure node archives its active descendants together. Project archive is a status transition, not physical deletion.
- A project must retain at least one active Project Manager.
- Templates are validated when captured and applied, with limits of 1,000 nodes and 128 levels. Invalid or oversized templates fail without partial writes.
- Mutations write an audit event in the same database transaction. A database or audit failure rolls back the operation.
- Inaccessible or cross-organization projects resolve as not found. Invalid structure inputs return HTTP 400; role failures return HTTP 403; duplicate project codes, stale versions, and last-manager conflicts return HTTP 409.

## Initial API surface

All routes are under `/api/v1/organizations/{organization_id}/projects/` and use the authenticated session plus CSRF protection for writes:

- `GET/POST /` — list and create projects;
- `GET/PATCH /{project_id}/` — read and versioned update;
- `POST /{project_id}/archive/` — archive project;
- `GET/POST /{project_id}/members/`, `DELETE /{project_id}/members/{membership_id}/` — project assignments;
- `GET /{project_id}/members/available/` — active organization members assignable by a project manager;
- `GET/POST /{project_id}/nodes/`, `PATCH /{project_id}/nodes/{node_id}/`, `POST /{project_id}/nodes/{node_id}/archive/` — machine structure;
- `GET/POST /{project_id}/node-templates/`, `POST /{project_id}/node-templates/{template_id}/apply/` — reusable structure snapshots.

## Acceptance

Stage 3 is complete when project and node authorization is covered across two organizations and project roles; database migrations apply on PostgreSQL; tree creation, reparenting, archival and template application preserve structure invariants under failure and concurrency; audit history is verified; and users can create, view and manage projects and machine trees in the Polish UI.

**Verification:** all acceptance areas are covered by `backend/projects/tests/test_project_api.py` and the existing identity/tenant tests. Full backend suite: 20 passed. PostgreSQL migration check: no model drift. Django system check and Ruff pass. Frontend typecheck and ESLint pass. The running local application (`http://localhost:3000`) rendered the authenticated Polish organization/project workspace; no test records were written into the existing user's organization. See `docs/ARCHITECTURE_REVIEW.md` for the scoped technical review and the still-open Stage 0 product/operator decisions.

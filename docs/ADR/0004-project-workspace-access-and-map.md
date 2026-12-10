# ADR 0004: Project access and shared map behavior

- Status: accepted for Stage 3
- Date: 2026-12-10
- Context: resolve the v2.0 Stage 3 project-access gate and implement the Project Workspace bounded context

## Decision

- All active members of a company can read that company's projects, folders and tasks. The MVP has no private-project visibility flag.
- Company owners/admins have company-wide project write access and alone manage project assignments.
- Project managers may create projects; the creator is assigned automatically. Managers can edit/archive projects and manage folders only while assigned.
- Editors can change tasks and shared map positions only while assigned. Observers are read-only.
- Project membership narrows, but never expands, capabilities granted by the organization role. Assignments are allowed only for active company members whose role is project manager or editor. Each request rechecks both membership layers.
- The map stores one shared project/folder node layout in PostgreSQL. Only authorized project writers may update positions; the API does not accept arbitrary edges or cross-project nodes.
- Project creation with any number of initial folders and their initial positions is one transaction. Folder ordering is persisted separately as an ordered project-scoped operation.
- Project and folder progress is derived from completed active tasks; archived tasks and tasks in archived folders are excluded. Empty folders report 0%.

## Consequences

- Company members can discover project content without a separate project assignment; editors and project managers still need an assignment to write.
- A stale project assignment does not preserve access after company membership is deactivated or the organization role is changed.
- Archived folders remain in storage but disappear from the active map and project denominator.
- Layout and progress are database-backed, so reloads and new sessions observe the current shared state.
- Future private projects or per-project visibility require a later approved product decision.

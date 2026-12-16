# MachineCore — project workspace

Project Workspace implementation guide for v2.0, amended by ADR-0007. Project Workspace owns projects, project memberships, recursive folders, tasks and shared map positions. It depends on Accounts & Organizations for the active organization context, membership and role decisions, and the narrow audit interface. It does not import identity provider state or accept organization ownership from the browser.

## Data and invariants

- Every project, project membership, folder, task and map position carries its organization ID.
- A project belongs to one organization. Folder and task writes are created from server-loaded parents in that organization. A folder parent must belong to the same project and organization; ancestry cannot contain cycles.
- A project plus all initial folders and initial map positions is one PostgreSQL transaction. Any invalid folder rolls back the full creation.
- Folders can be nested to any depth. Their order is a project-scoped sequence and can be changed as one atomic request.
- Each folder has a persisted color selected from the supported UI palette; API validation rejects values outside that palette.
- Archiving a folder archives its descendant subtree, hides all its map nodes and excludes their active tasks from project progress. Records and positions remain recoverable; restoring the subtree root restores its descendants.
- An active task has a completion state and can be archived/restored. Only non-archived tasks in non-archived folders contribute to progress. An empty folder reports 0%.
- Project progress is the completed active task count divided by all active tasks across active folders. It is not the mean of folder percentages and is never independently editable.
- Map node IDs are checked against the selected project. The browser may move node positions but cannot create arbitrary edges or point a node at a foreign folder.

## Authorization

- The active organization is resolved from the Django session and verified against active membership on every request.
- All active company members may read company projects, folders and tasks. A project ID in the URL is scoped by the active organization before a response is formed.
- Owners/admins read and write projects across their company and manage project assignments.
- Project managers can create projects and manage project structure only while actively assigned. A manager creating a project is assigned automatically.
- Editors can create, edit, complete, archive and delete tasks, and save the shared map only while assigned to that project.
- Observers can read company projects but cannot change them.
- A project assignment never grants more capability than the organization role. Only active project-manager/editor company members can receive assignments. Changes to organization membership or role are rechecked on every request.
- Platform administrators receive no project membership by default.

## HTTP surface

- `GET/POST /api/v1/projects/` — list and create.
- `GET/PATCH /api/v1/projects/{id}/` — project details and metadata.
- `POST /api/v1/projects/{id}/archive/` — archive/restore with `{ "archived": true|false }`.
- `GET/POST /api/v1/projects/{id}/folders/`; folder creation accepts optional `parent_folder_id`; `POST /api/v1/projects/{id}/folders/reorder/`.
- Initial project folders and folder create/update accept `color` from the supported palette.
- `GET/PATCH /api/v1/projects/folders/{id}/`; `POST /api/v1/projects/folders/{id}/archive/`.
- `GET/POST /api/v1/projects/folders/{id}/tasks/`; `GET/PATCH/DELETE /api/v1/projects/tasks/{id}/`.
- `POST /api/v1/projects/tasks/{id}/complete/` and `/archive/`.
- `GET/PUT /api/v1/projects/{id}/map-layout/`.
- `GET/POST /api/v1/projects/{id}/members/`; `DELETE /api/v1/projects/{id}/members/{membership_id}/`.

## Failure modes and recovery

Database validation or transaction failure leaves no partial project/folder/map state. Requests that select a project, folder, task or map node outside the active organization/project fail without revealing that record. Invalid or cross-project folder parents, cyclic ancestry, invalid map coordinates, duplicate nodes, stale project membership, archived-parent writes and incomplete reorder lists fail validation or authorization without a partial update. Map positions remain in PostgreSQL and are reloaded on each page visit; a browser refresh does not reset the shared layout.

## Acceptance evidence

Pytest covers atomic project creation, arbitrary user-named folders, empty and uneven task progress, archived-folder exclusion, project-manager/editor capability boundaries, cross-tenant resource denial and saved map positions read in a subsequent request. Frontend lint, TypeScript checking and production build cover React Flow integration and the workspace routes.

## Project lifecycle

Projects appear in creation order. The sidebar groups archived projects below active projects. The minus button enables selection and offers archive, restore and permanent deletion according to permissions. `POST /api/v1/projects/lifecycle/` accepts `project_ids`, `action` (`archive`, `restore` or `delete`) and `confirmation` with value `USUŃ` for deletion. Owners and company administrators can delete. Assigned project managers can archive and restore. The operation validates all selected projects in the active company and rolls back database changes on failure. See ADR 0013 for storage cleanup and recovery.

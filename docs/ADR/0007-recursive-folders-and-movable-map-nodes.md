# ADR-0007: Recursive folders and movable map nodes

- Status: Accepted
- Date: 2026-12-10
- Context: Project Workspace in MachineCore v2.0

## Context

The v2.0 MVP initially limited folders to one level, pending a separate product decision. The product owner explicitly approved recursive folder nesting and clarified that folders must be movable individually on the shared map. The existing React Flow view supplied calculated `nodes` without handling `onNodesChange`, so drag positions were not retained as controlled state. The later-folder API also attempted to create a map position with an unsupported model field.

## Decision

- A project folder may have an optional parent folder; the parent must belong to the same project and organization. The hierarchy may have any depth and cannot be cyclic.
- Initial project creation may reference earlier folder rows as parents. Later folder creation accepts a server-scoped `parent_folder_id`.
- The map connects roots to the project and each nested folder to its parent. Each authorized editor can select, drag, and persist individual nodes in the shared project layout.
- The map has a view mode where clicking a folder opens it and an edit mode that reveals map-based folder creation controls. Dragging remains available in either mode; a successful drag updates local map state without reloading the workspace.
- A folder may own tasks and content while also containing child folders. Project progress counts active tasks across every active folder; a folder node reports only tasks directly owned by that folder.
- Archiving a folder archives its descendant subtree. Restoring the subtree root restores its descendants. Existing positions and content remain recoverable.
- Existing flat projects are represented as root folders by the nullable parent field; no data backfill is required.

## Consequences

The Project Workspace context owns the parent relationship, authorization, cycle and same-project checks, map edge construction, and subtree archive behavior. The API exposes only active folders in the project workspace and requires tenant/project scoping when resolving a parent. Sidebar and project-creation forms must preserve the hierarchy. API tests cover nested initial/later creation, scoped parents, subtree restore and durable map coordinates.

## Rejected options

- Keep a single folder level: conflicts with the product owner's explicit approval.
- Store hierarchy only in the browser: cannot enforce tenant/project boundaries, preserve shared state or validate parent relationships.
- Let map edges define folder parentage: arbitrary edge editing would add a second, ambiguous source of domain truth.

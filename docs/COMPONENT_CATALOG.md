# Component Catalog — Stage 4

Status: implementation in progress on `codex/stage-4-component-catalog`.

## Ownership and dependencies

The `component_catalog` Django app owns global reference manufacturers, categories, units and components, plus organization-private curated component records. It depends on Organization only for tenant ownership, Identity & Access for the verified active organization and role, and the audit service for private catalog mutations. Project quantities, tags, offer prices, historical costs and project placements are not catalog fields.

Platform staff maintain shared reference rows through Django admin. Active organization members can read the shared catalog and their active organization's private catalog. Owner, Admin, Project Manager, Engineer and Procurement roles can create, edit and archive private records; Viewer can only read. Every private lookup is scoped to the active organization resolved by middleware, and a mismatched organization URL is rejected.

## Identity and data policy

When a manufacturer and MPN are supplied, a private component identity is the trimmed, case-folded `(organization, manufacturer, MPN)` tuple. PostgreSQL uniqueness prevents duplicate identities within one organization. Archived records reserve their identity. A private entry may refer to a shared component, but it can hold its own notes, technical overrides and document links. This does not alter the shared record or create project quantity/cost data.

Technical parameters are a JSON object. Component documentation in Stage 4 consists of up to 20 HTTPS metadata links per private component; uploaded binaries and durable file handling are deferred to Stage 8. Invalid JSON shapes and non-HTTPS links fail validation. Database/audit failures roll back catalog mutations. Duplicate identity returns HTTP 409; a foreign tenant record resolves as 404.

## Acceptance

- Global shared reference records and organization-private entries have separate ownership and visibility.
- Tenant scope, role permissions, normalized duplicate identity, document link validation, and audit events are covered by API tests.
- Reusing a catalog entry does not store project quantities or overwrite historical project data.
- The Polish catalog UI supports browsing shared/private entries and creating private catalog records.
- Migrations apply on PostgreSQL; Django checks, backend tests, Ruff, frontend typecheck and ESLint pass before marking Stage 4 complete.

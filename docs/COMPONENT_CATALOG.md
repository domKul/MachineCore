# Component Catalog — Stage 4

Status: complete; acceptance checks passed on `codex/stage-4-component-catalog`.

## Ownership and dependencies

The `component_catalog` Django app owns global reference manufacturers, categories, units and components, plus organization-private curated component records. It depends on Organization only for tenant ownership, Identity & Access for the verified active organization and role, and the audit service for private catalog mutations. Project quantities, tags, offer prices, historical costs and project placements are not catalog fields.

Platform staff maintain shared reference rows through Django admin; admin mutations append audit events. Active organization members can read the shared catalog and their active organization's private catalog. Owner, Admin, Project Manager, Engineer and Procurement roles can create, edit and archive private records; Viewer can only read. Every private lookup is scoped to the active organization resolved by middleware, and a mismatched organization URL is rejected.

## Identity and data policy

When both a manufacturer and MPN are supplied, a private component identity is the trimmed, case-folded `(organization, manufacturer, MPN)` tuple. PostgreSQL uniqueness prevents duplicate identities within one organization. If either identity value is blank, the record does not participate in this uniqueness rule. Archived records reserve their identity. A private entry may refer to a shared component, but it can hold its own notes, technical overrides and document links. This does not alter the shared record or create project quantity/cost data.

Technical parameters are a JSON object. Component documentation in Stage 4 consists of up to 20 HTTPS metadata links per private component; uploaded binaries and durable file handling are deferred to Stage 8. Invalid JSON shapes, malformed/non-HTTPS links, and links containing credentials fail validation. Database/audit failures roll back catalog mutations. Duplicate identity returns HTTP 409; a foreign tenant record resolves as 404.

## API and user flow

Routes under `/api/v1/organizations/{organization_id}/catalog/` provide a combined shared/private listing with `q` search, creation and scoped detail updates. Private records can be archived; ordinary catalog reads omit archived entries. The Polish UI supports search across names, manufacturers, MPNs and categories; creating from a global reference; editing; archive; technical JSON parameters; and HTTPS documentation links. Global manufacturers, categories, units and reference components are curated in Django admin by platform staff.

## Acceptance

- Global shared reference records and organization-private entries have separate ownership and visibility.
- PostgreSQL enforces normalized private duplicates only when both manufacturer and MPN are present; same-organization duplicates return HTTP 409, including for archived entries. Different organizations can reuse the same identity.
- API tests cover organization scoping, role permissions, duplicate identity behavior, HTTPS link validation, private mutation audit, and independent organization extensions of shared components.
- Shared reference edits through Django admin are audited. Catalog models own no project placements, quantities, tags, prices, or historical cost snapshots; later project use records these separately.
- The Polish catalog UI supports searching shared/private entries, creating from a reference, editing, archiving, and maintaining technical parameters and documentation links.
- Migration `component_catalog.0002_remove_organizationcomponent_uniq_org_catalog_manufacturer_mpn_and_more` applied on local PostgreSQL. Django checks, migration drift check, Ruff, all 26 backend tests, frontend ESLint/typecheck, and production frontend build pass. Frontend home and catalog routes and backend readiness return HTTP 200.

Uploaded document binaries and durable file operations are deferred to Stage 8. Stage 4 stores validated HTTPS document-link metadata only.

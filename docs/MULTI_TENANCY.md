# MachineCore — tenant isolation for v2.0

Status: mandatory design baseline. PostgreSQL uses one shared database and schema with explicit `organization_id` on tenant-owned records.

## Request and use-case context

1. Authenticate a Django session.
2. Resolve a requested active organization from route/header/session selection. Treat it as a selector only, never proof of access.
3. Verify active membership in an active organization and the required organization role.
4. Resolve project membership where project restrictions apply.
5. Construct a server-trusted context containing actor, organization, permission set, correlation ID and optional project/folder scope.
6. Pass this context to application use cases and scoped queries. Recheck ownership of each related object and file.

Organization switching is an explicit backend-validated operation. Client-supplied organization, project, folder and object IDs are untrusted selectors. Do not copy a client value into a trusted authorization context.

## Enforcement layers

- **Database:** non-null tenant IDs, scoped uniqueness, foreign keys, tenant-prefixed indexes and transactions. Add composite constraints where the relationship can be expressed safely.
- **Application:** use cases require an authorization context for tenant writes; referenced records must match the same organization/project/folder.
- **API:** permission classes enforce authentication, organization membership, role, project access and object access. Pick a consistent 404/403 policy to limit enumeration.
- **Files and exports:** opaque storage keys do not grant access. Load metadata in tenant scope and authorize before streaming or export.
- **AI jobs:** persist organization, project, folder, requester and item IDs. Worker reloads rows and revalidates current access/state; it never trusts raw UUIDs alone or reuses a browser session.
- **Audit:** record role changes, invitations, access denials and high-risk changes without leaking secret values or page content.

## Role and project scope

The v2.0 role matrix is approved. Organization roles are owner, administrator, project manager, editor and observer. Owners/admins manage company settings, members and invitations. Project managers manage assigned projects and their folders; editors change allowed content in assigned projects but do not manage members or project structure; observers read only. Project scope and feature permissions are enforced in the relevant use cases. A platform administrator is a separate platform capability and has no default access to customer data. Creating a company provisions an owner invitation instead of granting the platform administrator company membership.

An organization role sets maximum capability. Project membership may narrow which projects are visible/editable but cannot grant a capability the organization role lacks. Whether projects default to visible to all organization members or require explicit assignment remains an approval choice.

## PostgreSQL Row Level Security

RLS is a possible defense-in-depth layer, not a substitute for application checks. Defer activation until transaction scope, connection reuse, migrations, admin access and worker context have been demonstrated. If adopted, use transaction-local tenant variables, `SET LOCAL` in every tenant transaction, a non-owner application role without `BYPASSRLS`, and fail closed when context is missing. Keep platform-wide administration explicit and separately audited.

## Required adversarial scenarios

- Guess another organization's project, folder, task, component, folder-component, price history, AI job/result, note, link, file or attachment ID.
- Switch organization selector to a company without membership; test inactive membership and archived organization/project/folder.
- Submit a valid foreign project/folder/component/file ID during create, move, attach, price approval or bulk update.
- Exercise search, filters, pagination, nested relations and export with cross-tenant IDs.
- Download or delete using another tenant's metadata ID or storage key.
- Reuse an invitation after acceptance/revocation/expiry or accept with a different email identity.
- Revoke membership or archive a folder after an AI job is queued but before it is processed/approved.
- Race price approval with a manual price change and assert stale proposal is rejected.

Use at least two organizations with distinct fixtures. Assert both permitted access and denied access; responses and logs must not reveal foreign tenant data.

# MachineCore — multi-tenant isolation

Status: mandatory design baseline. Shared PostgreSQL database and schema with `organization_id` is the initial tenancy model.

## Request context

1. Authenticate a Django session.
2. Resolve the requested active organization from an explicit route/header/session selection; never treat it as proof of access.
3. Verify the user has an active membership in an active organization and the required organization role.
4. Resolve project membership and project-specific restrictions when the operation is project scoped.
5. Build an immutable request/use-case context containing actor, organization, permissions, correlation id, and optional project. Do not accept client values as already authorized context.
6. Scope every query and mutation using that context. Recheck ownership on related objects and file references.

Organization switching is an explicit backend-validated operation. A UI selection is not an authorization boundary. Background jobs persist organization and initiating actor IDs and revalidate the state at execution; they do not reuse request sessions.

Stage 2 implementation: Django middleware reloads the session-selected active organization and active membership on every request. Organization-scoped API routes require that resolved organization to match the URL and check the required role. The switch endpoint accepts only organizations with an active membership. APIs for platform organization creation, member administration, invitations, and invite acceptance use the same session and role checks.

Stage 3 implementation: project routes are nested under the active organization and query projects through that organization. Organization owners, admins and project managers can manage projects; other members see only projects where they have an active project membership. Project nodes are always resolved through both the authorized project and active organization. Project assignment rejects users without active membership in that organization. Organization-owned node templates can be applied only within the active organization to a project the user can edit. Moving nodes locks the project and validates the destination parent in the same project before committing.

## Enforcement layers

- **Database:** non-null tenant keys, tenant-prefixed indexes, scoped uniqueness, referential integrity/composite constraints where practical, transactions for critical changes.
- **Application:** tenant context required for tenant repositories/query services; mutations check owner IDs of every referenced object; serializers reject or ignore untrusted owner IDs according to endpoint contract.
- **API:** permission classes for authentication, organization membership, role, project access, and object-level access; consistent 404/403 policy chosen to limit enumeration.
- **Files and exports:** opaque storage keys never replace authorization. Resolve metadata under tenant scope and authorize before streaming/exporting.
- **Jobs:** include tenant context and use tenant-scoped service entry points; do not allow tasks with only raw object UUIDs.
- **Audit:** record cross-tenant access denials and high-risk administrative actions without leaking secrets.

## Row Level Security decision

RLS is a possible defense-in-depth layer, not a substitute for application checks. Defer activation until tested with Django connection reuse, atomic transactions, Celery task context, migrations, admin access, health checks, and connection pooling. If adopted, use transaction-local tenant variables, enforce `SET LOCAL` within every tenant transaction, use a non-owner application DB role without `BYPASSRLS`, and verify behavior under pooled connections. Any missing context must fail closed. Keep platform-wide/global reference access explicitly separate.

## Required adversarial scenarios

- Guess another organization's project, component, offer, import job, revision, document, export, and nested child IDs.
- Change organization selector/header/session to an organization without active membership.
- Use a valid project UUID from another tenant in create/update/move/attach requests.
- Reuse a tenant-owned object ID through search, filters, bulk endpoints, pagination, reports, and exports.
- Download or delete a file using another organization's metadata ID or storage key.
- Replay an invite after acceptance/revocation/expiry, or accept with a different email/account.
- Execute delayed/retried Celery tasks after membership revocation or project archival.
- Test transaction rollback and concurrent changes during invite acceptance, role change, approval, and imports.

Responses and logs must not reveal foreign tenant data. Tests should include distinct fixtures for at least two organizations and assert both allowed and denied paths.

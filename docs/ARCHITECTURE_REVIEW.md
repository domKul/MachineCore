# MachineCore — architecture review checklist

Status: prepared for product/operator review; not approved. This checklist consolidates decisions named in the master specification and architecture documents. Existing Stage 1 and Stage 2 code does not itself constitute approval of the Stage 0 architecture.

## Proposed baseline to review

The system is a Polish-first modular monolith using Next.js, Django/DRF, PostgreSQL and same-site Django sessions. Tenant records share a database schema and carry explicit organization ownership. Backend application services enforce organization and project access. PostgreSQL RLS remains a possible defense-in-depth measure, not an assumed requirement. Files use a private persistent VPS volume, with PostgreSQL metadata and backend-authorized access. Price values retain explicit currency and tax basis; unknown VAT stays unknown. Approved estimates and revisions preserve immutable snapshots. Supplier-page import is best effort, guarded against SSRF, and never bypasses authentication or site protections.

These are proposed defaults from the existing architecture and specification; this checklist does not silently finalize open product or operational decisions.

## Coverage of the master specification

| Required architecture item | Document(s) |
|---|---|
| C4 system and container diagrams | `docs/ARCHITECTURE.md` |
| PostgreSQL ERD and entities | `docs/DATABASE_SCHEMA.md` |
| DDD model, bounded contexts and dependencies | `docs/DOMAIN_MODEL.md`, `docs/ARCHITECTURE.md` |
| Tenant isolation and authorization | `docs/MULTI_TENANCY.md`, `docs/SECURITY.md` |
| Users, invitations, roles, sessions and API authorization | `docs/DOMAIN_MODEL.md`, `docs/MULTI_TENANCY.md`, `docs/SECURITY.md` |
| Supplier offers, price snapshots and import jobs | `docs/PRICE_IMPORT.md`, `docs/DATABASE_SCHEMA.md` |
| Celery tasks, scheduling and failure handling | `docs/PRICE_IMPORT.md`, `docs/DEPLOYMENT.md` |
| SSRF protections and optional Playwright isolation | `docs/SECURITY.md`, `docs/PRICE_IMPORT.md`, `docs/ARCHITECTURE.md` |
| Private VPS file storage | `docs/SECURITY.md`, `docs/DATABASE_SCHEMA.md`, `docs/DEPLOYMENT.md` |
| Repository structure and contributor rules | `README.md`, `AGENTS.md` |
| Testing, coding standards and CI/CD | `docs/TESTING.md`, `docs/CODING_STANDARDS.md`, `docs/DEPLOYMENT.md` |
| Deployment, backup and recovery | `docs/DEPLOYMENT.md`, `docs/SECURITY.md` |
| Implementation stages and acceptance criteria | `docs/IMPLEMENTATION_PLAN.md` |

The requested architecture artifacts are present. This coverage check does not replace review of their technical content or the decisions below.

## Decisions requiring review

| Topic | Proposed baseline | Decision needed |
|---|---|---|
| Authentication | Django session cookie, same-site, CSRF protected | Confirm for browser clients and future integrations |
| Organization roles | Owner, Admin, Project Manager, Engineer, discipline roles, Procurement, Viewer | Approve the role matrix and whether project-level overrides are needed at launch |
| PostgreSQL RLS | Defer until transaction, connection reuse, worker and admin behavior are proven | Approve deferral or require RLS before tenant business modules |
| File storage | Private persistent volume on the VPS; server-generated keys; access checked by API | Confirm storage target; choose maximum upload sizes, retention and antivirus expectations |
| Email | Provider is not selected | Name provider/domain owner or defer email delivery integration |
| VAT and currency | Decimal amounts, explicit currency/tax basis; no inference or implicit conversion | Confirm PLN defaults and whether estimates need explicit VAT handling in the first release |
| Revision snapshots | Approved revision is immutable and reproducible | Confirm snapshot scope and restore semantics before revision implementation |
| Backup objectives | Encrypted offsite database and file backups; restore drill required | Set target RPO/RTO, retention and operational owner |
| Expected scale | Shared PostgreSQL schema and modular monolith | Give expected organization/user/project/file scale or accept a small initial deployment assumption |
| Browser rendering for imports | Optional isolated worker only when a permitted source requires it | Confirm that it stays out of the initial deployment |

## Architecture review outcome

- Reviewer: pending
- Date: pending
- Outcome: pending approval
- Required changes / conditions: pending

After the decisions above are recorded, update the relevant architecture documents and this outcome. Stage 3 implementation has begun at the user's direct instruction; that instruction does not record the architecture decisions or change this checklist's pending review outcome.

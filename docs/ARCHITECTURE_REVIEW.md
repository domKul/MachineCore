# MachineCore — architecture review checklist

Status: approved by the product owner on 2026-12-08. This checklist consolidates decisions named in the master specification and architecture documents. The technical baseline was reviewed on the same date.

## Proposed baseline to review

The system is a Polish-first modular monolith using Next.js, Django/DRF, PostgreSQL and same-site Django sessions. Tenant records share a database schema and carry explicit organization ownership. Backend application services enforce organization and project access. PostgreSQL RLS remains a possible defense-in-depth measure, not an assumed requirement. Files use a private persistent VPS volume, with PostgreSQL metadata and backend-authorized access. Price values retain explicit currency and tax basis; unknown VAT stays unknown. Approved estimates and revisions preserve immutable snapshots. Supplier-page import is best effort, guarded against SSRF, and never bypasses authentication or site protections.

The product owner approved this baseline on 2026-12-08. The decisions below distinguish approved architecture choices from operational parameters intentionally deferred until their implementation or production deployment.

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

## Approved decisions and deferred operational parameters

| Topic | Approved decision | Follow-up / deferred parameter |
|---|---|---|
| Authentication | Django same-site session cookies with CSRF protection for browser clients. | Any future non-browser integration gets an explicitly reviewed auth flow. |
| Organization roles | Approve Owner, Admin, Project Manager, Engineer, discipline roles, Procurement and Viewer; project-level membership roles/overrides are allowed under backend authorization. | Keep the detailed permission matrix in the owning context and test it as each context ships. |
| PostgreSQL RLS | Defer RLS; application services, scoped queries and tenant-boundary tests are the required controls for the initial architecture. | Reconsider after connection reuse, transaction, worker, migration and admin behavior can be proven; RLS remains defense in depth. |
| File storage | Approve a private persistent VPS volume, server-generated storage keys, PostgreSQL metadata and backend-authorized access. | Set upload limits, retention and antivirus expectations before production document upload is enabled. |
| Email | Email integration remains provider-agnostic; no provider is selected now. | Select provider and domain owner before enabling production email delivery. |
| VAT and currency | Approve Decimal money, PLN regional defaults, explicit currency and tax basis, unknown VAT as unknown, and no implicit tax inference or FX conversion. | Confirm concrete estimate/VAT UX and conversion records before Cost Management implementation. |
| Revision snapshots | Approve immutable, reproducible snapshots for approved estimates and revisions. | Define exact snapshot payload and restore workflow before Stage 9 implementation. |
| Backup objectives | Approve encrypted offsite database and file backups plus a demonstrated restore drill. | Set numeric RPO/RTO, retention, key custody and operational owner before production. |
| Expected scale | Approve shared-schema PostgreSQL and the modular monolith for a small initial deployment. | Quantify tenant, user, project and file expectations before capacity planning or scale-out. |
| Browser rendering for imports | Keep Playwright/browser rendering out of the initial mandatory deployment; add only for a permitted source that requires it and after isolation controls are reviewed. | Revisit with the relevant supplier adapter. |

## Architecture review outcome

- Technical reviewer: Codex, repository-level review; product owner: user.
- Date: 2026-12-08.
- Outcome: approved. The product owner explicitly approved the proposed architecture and all decisions in this checklist. The technical review found no blocking issue for the Stage 3 `projects` context. Tenant scoping, inward dependency direction, transaction/audit boundaries, Decimal project budgets, PostgreSQL-backed persistence, and Polish UI align with the approved baseline.
- Conditions: deferred operational parameters listed in the table are intentional follow-ups and must be resolved at the stated implementation or production gate. They do not block Stage 0 approval.

Approval was recorded after the user said “Zatwierdzam wszystko” in this chat. No other architecture choices are implied beyond the approved baseline and explicit follow-ups above.

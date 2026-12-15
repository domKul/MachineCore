# MachineCore — v2.0 architecture review

Status: **approved by the product owner on 2026-12-09**. This v2.0 baseline replaces the business architecture previously reviewed against v1.2. Operational values listed below remain gated until their relevant implementation/production stage.

## Coverage

| v2.0 Stage 0 requirement | Document |
|---|---|
| C4 context/container architecture | `ARCHITECTURE.md` |
| DDD contexts, ownership, aggregates and dependency direction | `DOMAIN_MODEL.md` |
| Tenant-aware PostgreSQL ERD and safeguards | `DATABASE_SCHEMA.md`, `MULTI_TENANCY.md` |
| Roles and tenant/project authorization | `MULTI_TENANCY.md` and this review |
| Navigation, React Flow map and project/folder flows | `UX.md` |
| File storage lifecycle and security | `SECURITY.md`, `DATABASE_SCHEMA.md` |
| Manual AI flow, SSRF, prompt injection and failures | `PRICE_AI.md`, `SECURITY.md` |
| API conventions | `API_CONVENTIONS.md` |
| Testing and CI strategy | `TESTING.md`, `DEPLOYMENT.md` |
| Local/production topology and release boundary | `ARCHITECTURE.md`, `DEPLOYMENT.md` |
| Backup/recovery plan | `BACKUP_RECOVERY.md` |
| Sequencing and contribution rules | `IMPLEMENTATION_PLAN.md`, `AGENTS.md` |

## Proposed baseline decisions

| Decision | Proposal | Alternative / consequence |
|---|---|---|
| Application shape | Django/DRF modular monolith, PostgreSQL, Next.js | Microservices add deployment and data coordination costs without a current need. |
| DDD style | Pragmatic bounded contexts, explicit ownership and inward dependencies; no repository abstraction for simple CRUD | A rigid layered framework would add ceremony without protecting additional invariants. |
| Tenancy | Shared PostgreSQL schema with explicit `organization_id` and server-side authorization | Schema/database per tenant adds operational complexity; reconsider only if isolation needs change. |
| Browser auth | Django same-site session, HttpOnly cookie and CSRF | Browser JWT storage increases token exposure and is unnecessary for this app. |
| Project structure | Organization → project → recursive user-named folders → content | No machine hierarchy or fixed discipline templates; recursive folders are approved by ADR-0007. |
| Project map | React Flow mind-map with one shared project layout stored in PostgreSQL | Per-user map layouts diverge; arbitrary edges imply unsupported workflow semantics. |
| Progress | Derived from completed active tasks divided by all active tasks; equal weights | Stored editable percentages become inconsistent with task truth. |
| Files | Private persistent volume; PostgreSQL metadata; authorized backend streaming | Public object URLs risk cross-tenant exposure; private object storage is a later scale option. |
| Catalog price | Folder row owns accepted price snapshot; catalog edits do not mutate it | Live reference price would rewrite project history unexpectedly. |
| Price AI | Manual per-folder proposals with human approval; optional worker/Redis only if needed | Scheduled updates and direct model writes violate explicit v2.0 control flow. |
| RLS | Defer as optional defense-in-depth; application authorization remains required | Enabling before transaction/connection behavior is proven can cause leaks or false denials. |

## Remaining decisions

The product owner accepted the baseline and the role matrix below. A platform administrator is separate from all company roles. Its access was updated by ADR 0009: it may explicitly switch into an active company for administration without holding a company membership.

| Capability | Owner | Company admin | Project manager | Editor | Observer |
|---|---:|---:|---:|---:|---:|
| Manage company profile, members, invites and company roles | Yes | Yes | No | No | No |
| Create projects | Yes | Yes | Yes | No | No |
| Edit/archive any project and manage its folders | Yes | Yes | Assigned projects | No | No |
| Edit tasks, components, files, notes and links | Yes | Yes | Assigned projects | Assigned projects | No |
| Change folder/project component price; approve AI proposal | Yes | Yes | Assigned projects | Assigned projects | No |
| View authorized company/project content | Yes | Yes | Assigned projects | Assigned projects | Read only |
| Permanently erase business data | No ordinary role; separate controlled retention procedure |  |  |  |  |

### Approved project access default

Every active company member can view the company's projects. Project managers and editors can write only in projects with an active `ProjectMembership`; company owners/admins retain company-wide project access. Owners/admins manage assignments. Project managers are automatically assigned when they create a project. No private-project visibility toggle is included in the MVP.

Project membership may narrow organization role access but never grant stronger capabilities. Project-member invitations and assignments are managed by company owners/admins.

1. **RLS:** keep disabled initially and require application checks; decide later only after dedicated PostgreSQL transaction/connection tests.
2. **File operations:** Stage 4 local testing uses a private Docker volume and configurable provisional limits; decide production volume/VPS, size and company quotas, retention/deletion window, final preview allowlist and antivirus scanning before accepting customer files.
3. **AI integration:** approve OpenAI as preferred configurable provider or name another; choose maximum items/job, page bytes, timeout, retries and spend budget before Stage 6. Confirm manual approval for every accepted price (spec default).
4. **SMTP:** provider/domain and confirmation/reset email sender are not known.
5. **Backup/operations:** choose offsite provider, retention, key custodian, RPO/RTO and restore-drill owner before production.
6. **Deployment scale:** approve Linux VPS target; provider, domain, resource size and monitoring owner remain open.

## Risks and mitigations

- **Permission ambiguity:** project membership can be stale after role or company-membership changes. Recheck active company membership and role on each request; test at least two tenants.
- **Single host and file volume:** host/disk failure can affect database and files. Encrypted offsite coordinated backups and restore drills are mandatory before production.
- **AI extraction uncertainty and hostile pages:** prices may be absent, variants ambiguous, pages malicious or access blocked. Keep all results as proposals, require user approval and apply strict SSRF/egress controls.
- **Cross-context coupling:** Django app boundaries alone do not guarantee DDD. Keep private models within owners and add dependency checks as modules are introduced.
- **Legacy code divergence:** existing code/docs from v1.2 may describe features excluded from v2.0. Do not silently restore or migrate those contexts; plan data-preserving removals separately.
- **Unmeasured limits:** file quotas, AI spend and RPO/RTO are unknown. Do not claim production readiness until they are chosen and measured.

## Approval record

- Approval state: **approved**.
- Approved scope: v2.0 Stage 0 architecture baseline, DDD context map, proposed organization role matrix, UX structure, file/AI/security boundaries, test strategy and operational plan.
- Product-owner approval/date: user accepted on 2026-12-09.
- Conditions: resolve remaining operational parameters before the implementation stages identified above; no production deployment until backup, security and recovery gates pass.

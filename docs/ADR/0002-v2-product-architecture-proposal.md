# ADR 0002: MachineCore v2.0 product architecture

- **Status:** Accepted by product owner on 2026-12-09
- **Date:** 2026-12-09
- **Context:** The v2.0 master specification replaces v1.2's machine-specific engineering, procurement and scheduled price-import model with generic projects/folders/tasks, a reusable component catalog, files/notes and one manually triggered AI price proposal workflow.

## Decision proposal

Use a Django/DRF modular monolith and PostgreSQL with pragmatic DDD boundaries: Accounts & Organizations, Project Workspace, Catalog & Costs, Files & Notes, and Price AI. Keep tenant-owned records in one shared schema with explicit organization ownership and server-side authorization. Use same-site Django sessions. Represent each project as a mind map of the project node and one level of user-named folder nodes, with shared positions persisted in PostgreSQL. Store file bytes on a private persistent volume and metadata in PostgreSQL. Treat AI output as an untrusted proposal and require explicit, version-checked user approval before writing price/history. Introduce Redis/worker only if manual AI runtime requires asynchronous execution; no periodic scheduler.

## Alternatives considered

- Microservices or a strict Clean Architecture framework: deferred because independent deployment/scale needs are not known; strict scaffolding would add unnecessary code for simple CRUD.
- Tenant database/schema per organization or mandatory RLS: deferred due operational/connection complexity; explicit application authorization and tenant-aware constraints are mandatory regardless.
- Machine/discipline hierarchy, supplier offers, procurement, BOM, formal revisions and reports: excluded from v2.0 MVP; files may contain engineering documents without modeling every discipline.
- Automatic/periodic AI price updates or model write access: rejected by v2.0; manual request and human review preserve control.
- Public file URLs or client-side persistent business state: rejected due tenant privacy and durability requirements.

## Consequences

The role matrix, project access default, file limits/retention/scanning, SMTP provider, AI model/cost limits, backup RPO/RTO, and VPS sizing remain explicit approval decisions. The new design must be accepted before Stage 2. Existing v1.2 implementation and data require a separate migration/removal plan; this ADR does not authorize destructive changes.

## Approval

Accepted. Operational parameters remain open as listed in `docs/ARCHITECTURE_REVIEW.md`; resolve each before the stage that depends on it.

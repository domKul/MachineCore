# ADR 0001: Approve the MachineCore architecture baseline

- Status: Accepted
- Date: 2026-12-08
- Decision owner: Product owner
- Technical review: Codex repository-level review

## Context

Stage 0 architecture documents described a proposed modular monolith and named several open product and operational decisions. Stage 3 implementation was complete, but the repository had no record that the architecture baseline had been approved.

## Decision

The product owner explicitly approved the proposed baseline and all decisions in `docs/ARCHITECTURE_REVIEW.md` on 2026-12-08. The system will use the documented modular monolith, Next.js and Django/DRF, PostgreSQL shared schema with explicit tenant ownership, same-site Django sessions for browser clients, application-level tenant and project authorization, private persistent VPS file storage, Decimal money with explicit currency/tax basis, immutable approved snapshots, and best-effort SSRF-guarded supplier imports that do not bypass site protections.

The approved authorization model includes the documented organization roles and project-level membership roles. PostgreSQL RLS and the isolated browser worker are deferred as specified in the checklist. The initial scale assumption is a small deployment on the modular monolith and shared PostgreSQL schema.

Operational values not provided in the approved baseline remain explicit follow-ups rather than invented requirements: email provider/domain, file upload limits/retention/antivirus, numeric backup RPO/RTO/retention and owner, exact estimate VAT UX, revision payload/restore workflow, and quantified capacity assumptions. Each must be resolved before enabling its related production capability or beginning its owning stage.

## Consequences

- Stage 0 architecture gate is approved; subsequent business implementation may proceed under this baseline.
- Deferred parameters do not block approval, but their stated implementation and production gates remain mandatory.
- Changes to these baseline decisions require an updated review checklist and a superseding ADR.

## Review evidence

The repository-level technical review found no blocking issue for the Stage 3 project context. Stage 3 verification is recorded in `docs/PROJECTS.md` and `docs/IMPLEMENTATION_PLAN.md`.

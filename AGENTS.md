# MachineCore — instructions for contributors

## Project intent

MachineCore is a Polish-first, multi-tenant engineering management system for industrial machinery. The authoritative product requirements are in `MEMS_MASTER_SPECIFICATION_v2.0.md`; architecture decisions and implementation sequencing are documented under `docs/`.

## Working rules

- Work in a dedicated task branch. Keep each change focused, reviewable, and committed with a descriptive message.
- Follow the approved architecture and technology choices. Do not start business feature implementation before the Stage 0 architecture review is approved.
- Keep the initial system a modular monolith. Do not add microservices or infrastructure without a documented need.
- Preserve tenant boundaries in every read, write, export, background job, and file operation. Never trust a client-supplied organization identifier by itself.
- Use `Decimal` for monetary values. Preserve existing approved estimate/revision data during any migration; do not add new estimate or revision workflows unless a later approved specification requires them.
- Treat URL fetching as an SSRF-sensitive boundary. Do not bypass authentication, CAPTCHA, paywalls, bot protections, or source terms.
- Keep secrets out of Git. Do not commit uploaded customer files, generated exports, local environment files, or persistent runtime storage.
- Write code identifiers in English and user-facing UI in Polish (`pl-PL`).
- Follow the pragmatic DDD context ownership in `docs/DOMAIN_MODEL.md`: put business rules in domain/application code, not API views or serializers; keep dependencies inward and acyclic. Keep simple CRUD simple, and add abstractions only to protect a real invariant or external boundary.
- Add or update tests for implementation changes as required by the specification; do not remove tests to make checks pass.
- Update the relevant architecture and operations docs when a decision or behavior changes. Record significant decisions as ADRs in `docs/ADR/`.
- Do not perform destructive production operations or production migrations without the documented controlled procedure.

## Before implementation

Read the relevant architecture document and this file before changing code. For a new bounded context or external integration, state its ownership, dependencies, failure modes, tenant scope, and acceptance criteria in the pull request or an ADR.

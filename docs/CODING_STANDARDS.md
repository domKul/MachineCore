# MachineCore — coding standards

## General

- Python and TypeScript identifiers are English; interface copy is Polish (`pl-PL`). UTF-8 throughout.
- Prefer explicit names, small functions, typed boundaries, and simple CRUD where no domain rule requires extra layers.
- Follow SOLID/DRY/KISS/YAGNI; abstractions must have a concrete use. No circular bounded-context dependencies. Follow the v2.0 context map in `DOMAIN_MODEL.md`.
- Keep secrets, private uploaded files, generated exports, local env and runtime data out of Git.

## Backend

- Python, Django, DRF, Django ORM, migrations, OpenAPI, Gunicorn in production.
- Establish custom `AbstractUser` before first migration.
- Put business workflows and cross-record invariants in application use cases; put reusable business rules in domain policies/value objects when useful. Views translate HTTP, serializers validate/shape transport data, and neither coordinates business workflows.
- Let each bounded context own its Django models and migrations. Avoid private ORM model imports across contexts; expose narrow application interfaces, stable IDs or read projections. Use repositories/adapters only where they isolate a real external or persistence boundary; do not build a generic repository for simple CRUD.
- Keep dependencies directed inward and acyclic. The application layer may depend on domain rules; infrastructure implements application/domain ports; presentation calls application use cases.
- Require tenant context for tenant-owned queries and writes. Make ownership explicit in service APIs.
- Use `Decimal`/PostgreSQL `NUMERIC` for money, timezone-aware UTC timestamps, and explicit currency/tax/unit fields.
- Use database constraints for invariants that can be expressed safely in PostgreSQL; validate external inputs at boundary and domain commands.
- Ruff for lint/format; mypy or Pyright; pytest/pytest-django; Import-Linter; Bandit and pip-audit.

## Frontend

- Next.js, React, strict TypeScript, Tailwind, feature-based organization and reusable components.
- Generate API client from OpenAPI when it is stable and practical; avoid duplicating API contracts by hand.
- Keep session credentials out of localStorage. Include CSRF handling for unsafe same-origin requests.
- Expose loading, partial/failure, stale and manual-review states. Do not label uncertain AI proposals as verified prices.
- Use accessible labels, keyboard behavior and Polish locale formatting for dates, numbers and currency.
- Vitest, React Testing Library and Playwright for agreed critical flows.

## API, data, and naming

- REST resources use stable identifiers, pagination, filtering and consistent error shapes.
- Do not allow mass assignment of organization, approval, role or audit fields.
- Use explicit status enums with documented transitions. Never silently rewrite immutable snapshots.
- Migrations are reviewed and reversible where practical; production migrations use controlled deployment procedures.
- Significant design choices and tradeoffs go in `docs/ADR/`.

## Git and review

- One focused task per branch; descriptive commits; no unrelated files.
- Pull requests state scope, tenant/security impact, data/migration impact, tests/checks and known limitations.
- No production deploy from an unreviewed branch. Required checks must pass before merge/release.

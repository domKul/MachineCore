# MachineCore

MachineCore is a Polish-first engineering management system for industrial machinery. The authoritative product requirements are in `MEMS_MASTER_SPECIFICATION_v2.0.md`.

## Project documents

- [Master specification v2.0](MEMS_MASTER_SPECIFICATION_v2.0.md)
- [Architecture and C4 diagrams](docs/ARCHITECTURE.md)
- [DDD domain model](docs/DOMAIN_MODEL.md)
- [PostgreSQL schema and ERD](docs/DATABASE_SCHEMA.md)
- [Multi-tenant isolation](docs/MULTI_TENANCY.md)
- [Security design](docs/SECURITY.md)
- [Price import architecture](docs/PRICE_IMPORT.md) — legacy design; reconcile with v2.0 before implementing price AI
- [Testing strategy](docs/TESTING.md)
- [Coding standards](docs/CODING_STANDARDS.md)
- [Deployment, CI/CD and recovery](docs/DEPLOYMENT.md)
- [Implementation plan and acceptance criteria](docs/IMPLEMENTATION_PLAN.md)
- [Architecture review checklist](docs/ARCHITECTURE_REVIEW.md)
- [Project Engineering](docs/PROJECTS.md)

## Repository layout

```text
MachineCore/
  AGENTS.md
  MEMS_MASTER_SPECIFICATION_v2.0.md
  README.md
  docker-compose.yml
  .env.example
  frontend/
  backend/
  docs/
    ADR/
  infrastructure/
  storage/                 # runtime volume only; user files are never committed
```

The technical foundation uses a Next.js frontend, Django backend and PostgreSQL in a Docker Compose modular monolith. Product-specific stages follow the v2.0 implementation plan.

## Local development

1. Copy `.env.example` to `.env` and set a local `POSTGRES_PASSWORD`.
2. Start the development stack with `docker compose up --build`.
3. Apply database migrations with `docker compose exec backend python manage.py migrate`.

The frontend is available at `http://localhost:3000`; backend readiness and liveness are at `http://localhost:8001/healthz/ready` and `/healthz/live` (override with `MACHINECORE_BACKEND_PORT`). PostgreSQL is reachable only inside the Compose network. No production deployment is configured by default. Keep `.env` and runtime data out of Git.

## Status

Stage 1 is the technical foundation. The v2.0 plan is the source of truth for the new product sequence; older implementation documents must be reconciled before their business designs are reused.

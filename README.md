# MachineCore

MachineCore is a Polish-first engineering management system for industrial machinery. The authoritative product requirements are in `MEMS_MASTER_SPECIFICATION_v2.0.md`.

## Project documents

- [Master specification v2.0](MEMS_MASTER_SPECIFICATION_v2.0.md)
- [Architecture and C4 diagrams](docs/ARCHITECTURE.md)
- [DDD domain model](docs/DOMAIN_MODEL.md)
- [PostgreSQL schema and ERD](docs/DATABASE_SCHEMA.md)
- [Multi-tenant isolation](docs/MULTI_TENANCY.md)
- [Security design](docs/SECURITY.md)
- [Legacy price-import note](docs/PRICE_IMPORT.md) — superseded by v2.0
- [Manual price AI](docs/PRICE_AI.md)
- [API conventions](docs/API_CONVENTIONS.md)
- [UX structure](docs/UX.md)
- [Backup and recovery](docs/BACKUP_RECOVERY.md)
- [Architecture review and open decisions](docs/ARCHITECTURE_REVIEW.md)
- [Testing strategy](docs/TESTING.md)
- [Coding standards](docs/CODING_STANDARDS.md)
- [Deployment, CI/CD and recovery](docs/DEPLOYMENT.md)
- [Implementation plan and acceptance criteria](docs/IMPLEMENTATION_PLAN.md)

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
  infrastructure/
    Caddyfile              # production edge, added at Stage 7
  docs/
    ARCHITECTURE.md
    DOMAIN_MODEL.md
    DATABASE_SCHEMA.md
    MULTI_TENANCY.md
    SECURITY.md
    TESTING.md
    CODING_STANDARDS.md
    DEPLOYMENT.md
    API_CONVENTIONS.md
    BACKUP_RECOVERY.md
    PRICE_AI.md
    UX.md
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

Stage 1 technical foundation is complete. The v2.0 Stage 0 architecture proposal is being reviewed; product feature work waits for its approval. See `docs/IMPLEMENTATION_PLAN.md` and `docs/ARCHITECTURE_REVIEW.md`.

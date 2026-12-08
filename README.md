# MachineCore

MachineCore is a Polish-first engineering management system for industrial machinery. The current repository contains the approved product specification and Stage 0 architecture proposal; business functionality has not yet been implemented.

## Project documents

- [Master specification](MEMS_MASTER_SPECIFICATION_v1.2.md)
- [Architecture and C4 diagrams](docs/ARCHITECTURE.md)
- [DDD domain model](docs/DOMAIN_MODEL.md)
- [PostgreSQL schema and ERD](docs/DATABASE_SCHEMA.md)
- [Multi-tenant isolation](docs/MULTI_TENANCY.md)
- [Security design](docs/SECURITY.md)
- [Price import](docs/PRICE_IMPORT.md)
- [Testing strategy](docs/TESTING.md)
- [Coding standards](docs/CODING_STANDARDS.md)
- [Deployment, CI/CD and recovery](docs/DEPLOYMENT.md)
- [Implementation plan and acceptance criteria](docs/IMPLEMENTATION_PLAN.md)

## Proposed repository layout

```text
MachineCore/
  AGENTS.md
  MEMS_MASTER_SPECIFICATION_v1.2.md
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

This is the target layout, not a claim that the application stack exists. Stage 1 starts only after the Stage 0 architecture review and approval described in `docs/IMPLEMENTATION_PLAN.md`.

## Local development

Copy `.env.example` to `.env`, then run `docker compose up --build`. In another terminal, apply the initial schema with `docker compose exec backend python manage.py migrate`. The frontend is available at `http://localhost:3000`; the backend API status endpoint is `http://localhost:8001/api/v1/status` by default (override with `MACHINECORE_BACKEND_PORT`). The database is reachable only inside the Compose network. If frontend dependencies change while the named development volume exists, recreate it with `docker compose down -v` before starting again.

## Status

Architecture proposal has been accepted for implementation. Stage 1 technical foundation is in progress on its dedicated branch. See the master specification for scope and requirements.

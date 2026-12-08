# MachineCore

MachineCore is a Polish-first engineering management system for industrial machinery. The repository contains the product specification, the proposed architecture awaiting review, plus the Stage 1 technical foundation and Stage 2 identity and organization foundation.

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
- [Architecture review checklist](docs/ARCHITECTURE_REVIEW.md)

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

Copy `.env.example` to `.env`, then run `docker compose up --build`. Apply schema updates with `docker compose exec backend python manage.py migrate`. The frontend is available at `http://localhost:3000`; backend readiness and liveness are at `http://localhost:8001/healthz/ready` and `/healthz/live` by default (override with `MACHINECORE_BACKEND_PORT`). The database is reachable only inside the Compose network. To create the first platform administrator, run `docker compose exec backend python manage.py createsuperuser`; after login, the administrator can create the first organization. Public signup is disabled; new users join by invitation.

## Status

Stage 0 architecture documents are prepared and awaiting explicit review and approval. The Stage 1 technical foundation and Stage 2 identity implementation already exist; business feature work beyond identity remains gated on that review. Stage 2 includes verified-email login, Django session authentication, organization membership and switching, role-managed invitations, password recovery, and audit events. See the implementation plan and architecture review checklist for the current gate.

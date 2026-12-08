# MachineCore — architecture

Status: Stage 0 architecture baseline approved on 2026-12-08. This document describes the intended system; it is not evidence that all described services have been implemented. Approved choices and deferred operational parameters are tracked in `docs/ARCHITECTURE_REVIEW.md`.

## Goals and constraints

- One deployable modular monolith, organized around explicit business bounded contexts and inward dependency direction.
- PostgreSQL is the source of truth; Redis is disposable queue/cache infrastructure.
- Next.js / React / strict TypeScript frontend; Django / DRF backend; Celery workers and Beat; Docker Compose; Caddy at the public edge.
- Shared PostgreSQL database and schema with explicit organization ownership on tenant data.
- Polish-first interface and regional defaults (`pl-PL`, `Europe/Warsaw`, `PLN`).
- Persistent files live on a private VPS volume; PostgreSQL holds their metadata and authorization relationships.

## C4 — system context

```mermaid
 C4Context
   title MachineCore — System Context
   Person(engineer, "Inżynier / użytkownik organizacji", "Projektuje, wycenia i dokumentuje maszyny")
   Person(orgAdmin, "Administrator organizacji", "Zarządza członkami, rolami i ustawieniami")
   Person(platformAdmin, "Administrator platformy", "Zarządza usługą i globalnymi danymi referencyjnymi")
   System(machinecore, "MachineCore", "Wielofirmowy system zarządzania projektami inżynierskimi")
   System_Ext(supplierSites, "Witryny dostawców", "Opcjonalne źródła publicznych danych produktowych i ofert")
   System_Ext(mail, "Dostawca poczty", "Zaproszenia i odzyskiwanie konta")
   System_Ext(github, "GitHub", "Repozytorium i kontrole CI")
   Rel(engineer, machinecore, "Zarządza projektami, komponentami i kosztorysami", "HTTPS")
   Rel(orgAdmin, machinecore, "Zarządza organizacją", "HTTPS")
   Rel(platformAdmin, machinecore, "Administruje platformą", "HTTPS / panel administracyjny")
   Rel(machinecore, supplierSites, "Odczytuje dozwolone publiczne strony, z limitami")
   Rel(machinecore, mail, "Wysyła zaproszenia i wiadomości kont", "SMTP/API")
   Rel(github, machinecore, "Dostarcza zatwierdzone wersje i wyniki CI", "GitHub Actions")
```

External supplier sites are untrusted inputs. A user-provided URL never grants access to the user's browser session, internal network, or credentials.

## C4 — containers

```mermaid
 C4Container
   title MachineCore — Containers (target deployment)
   Person(user, "Użytkownik", "Przeglądarka")
   System_Boundary(system, "MachineCore — Docker Compose") {
     Container(edge, "Caddy", "Reverse proxy", "TLS termination, routing, request limits")
     Container(web, "Frontend", "Next.js / React / TypeScript", "Polish UI, server/client rendering")
     Container(api, "Backend API", "Django / DRF / Gunicorn", "Authentication, authorization, use cases, OpenAPI")
     Container(worker, "Celery Worker", "Python / Celery", "Bounded background jobs, including guarded price import")
     Container(beat, "Celery Beat", "Python / Celery", "Schedules due jobs; no business data ownership")
     ContainerDb(db, "PostgreSQL", "Relational database", "Business records, memberships, immutable snapshots, metadata")
     ContainerQueue(redis, "Redis", "Broker / result backend", "Transient job delivery; recoverable from PostgreSQL state")
     Container(storage, "Private file volume", "Docker persistent volume", "Documents, CAD files, generated exports")
     Container(browser, "Isolated browser worker (optional)", "Playwright", "Only when justified; restricted egress, no internal access")
   }
   System_Ext(sites, "Public supplier sites", "Untrusted HTTP(S) sources")
   Rel(user, edge, "Uses", "HTTPS")
   Rel(edge, web, "Routes UI requests")
   Rel(edge, api, "Routes API requests")
   Rel(web, api, "Same-site REST API", "HTTPS / session cookie + CSRF")
   Rel(api, db, "Reads and writes", "Django ORM / PostgreSQL")
   Rel(api, storage, "Authorized file operations")
   Rel(api, redis, "Enqueues jobs")
   Rel(worker, redis, "Consumes jobs")
   Rel(worker, db, "Persists job state and domain outcomes")
   Rel(worker, sites, "Guarded fetches")
   Rel(worker, browser, "Delegates optional rendering")
   Rel(browser, sites, "Restricted public egress")
   Rel(beat, redis, "Publishes scheduled tasks")
   Rel(beat, db, "Reads schedules / organization settings")
```

The optional browser container is not part of the initial mandatory deployment. Do not add it until a concrete, permitted source requires JavaScript rendering and the isolation controls are reviewable.

## Backend module boundaries

```mermaid
flowchart LR
  presentation[Presentation: REST / serializers / OpenAPI]
  application[Application: use cases / commands / queries]
  domain[Domain: entities / value objects / invariants]
  infrastructure[Infrastructure: ORM / files / queues / adapters]
  presentation --> application
  application --> domain
  infrastructure --> application
  infrastructure --> domain
```

Bounded contexts and allowed relationships are specified in `DOMAIN_MODEL.md`. Django apps can serve as packaging boundaries, but a Django app boundary alone does not guarantee architectural isolation. Cross-context calls should use explicit application interfaces and stable identifiers; avoid direct access to another context's private tables and models.

## Cross-cutting decisions

1. **Modular monolith.** One backend deployment and one PostgreSQL database keep transactions and operations tractable. Alternative: microservices; rejected initially because independent scaling/deployment needs are not established and distributed transactions would complicate tenant and revision invariants.
2. **Shared schema with tenant ID.** Explicit tenant ownership with database constraints, scoped query services, and optional later PostgreSQL RLS. Alternative: database/schema per tenant; deferred because tenant count, isolation requirements, and operational cost do not justify it yet.
3. **Django session authentication.** Same-site secure cookies plus CSRF for browser requests. Alternative: bearer JWT in browser storage; rejected due token theft exposure and unnecessary statelessness.
4. **PostgreSQL source of truth.** Durable import state, offers, and snapshots stay in PostgreSQL. Redis loss must not lose business records.
5. **Filesystem volume for binaries.** Private persistent storage is simpler on the specified VPS. Alternative: object storage; revisit if volume growth, replication, or multi-node deployment requires it.
6. **Adapter-based extraction.** Prefer API and structured data, then metadata and generic parsing, then reviewed per-site adapters, then optional isolated rendering or manual completion. No universal extraction guarantee is made.

## Data and transaction boundaries

- A use case that changes a business invariant runs in a database transaction (for example accepting an invite, approving a revision, or confirming an import).
- Approval of an import creates/updates catalog and offer records and appends a price snapshot atomically. Failed refreshes update attempt/job status but never erase the last successful observation.
- An approved revision or cost estimate captures immutable values needed to reproduce the approved result. Later offer refreshes cannot alter it.
- File bytes and PostgreSQL metadata cannot share a normal ACID transaction. Use staged upload, finalize metadata after durable write, periodic reconciliation, and compensating cleanup; document partial failure states.

## Operational topology

Compose services, networks, volumes, health checks, resource bounds, CI, deployment, backup and recovery are specified in `DEPLOYMENT.md`. PostgreSQL and Redis must not publish host ports in production. Secrets come from deployment environment/secret storage, never the repository.

## Open decisions for review

- Whether PostgreSQL RLS is added after validating Django connection pooling, transaction scope, migrations, and worker context propagation.
- Which mail delivery provider and domain are available.
- File size limits, retention, antivirus scanning, and exact RPO/RTO.
- Whether and when an isolated Playwright worker is needed.
- Whether private object storage is preferable to a VPS volume at expected scale.
- Exact roles/permission matrix and project-level override rules.

# MachineCore — architecture proposal for v2.0

**Aktualny zakres:** funkcje AI są odłożone zgodnie z ADR 0021. Opisy AI poniżej zachowano jako wcześniejszą propozycję.

Status: Stage 0 baseline approved by the product owner on 2026-12-09. The system is a single deployable modular monolith using Next.js, Django/DRF and PostgreSQL. This v2.0 baseline replaces the v1.2 business architecture.

## Goals and constraints

- Follow the business hierarchy **Organization → Project → Folder → Folder content**. Do not introduce machine trees, engineering discipline modules, procurement, BOM, formal revisions or reporting in the MVP.
- Keep PostgreSQL as the source of truth for business records, permissions, map positions, preferences and AI job state. Browser storage is not durable business storage.
- Use pragmatic DDD with explicit module ownership and inward dependencies. Keep ordinary CRUD direct; add domain/application abstractions where they protect a real invariant.
- Use a private persistent filesystem volume for file bytes and PostgreSQL for metadata and access relationships.
- Keep the initial runtime to web frontend, backend API and PostgreSQL. Introduce a separate worker and Redis only for manual AI work if synchronous processing is unsuitable. Never use Celery Beat or scheduled price refresh.

## C4 — system context

```mermaid
C4Context
  title MachineCore v2.0 — System Context
  Person(engineer, "Użytkownik firmy", "Zarządza projektami, zadaniami, komponentami i dokumentacją")
  Person(orgAdmin, "Administrator firmy", "Zarządza członkami, rolami i ustawieniami firmy")
  Person(platformAdmin, "Administrator platformy", "Obsługuje platformę; oddzielony od ról firmowych")
  System(mems, "MachineCore", "Wielofirmowa przestrzeń projektów inżynierskich")
  SystemDb(db, "PostgreSQL", "Dane biznesowe, sesje, uprawnienia, mapy i zadania AI")
  System_Ext(mail, "Dostawca SMTP", "Potwierdzenia kont, zaproszenia i odzyskiwanie hasła")
  System_Ext(ai, "Dostawca modelu AI", "Proponuje dane cenowe na jawne żądanie użytkownika")
  System_Ext(sites, "Publiczne strony produktów", "Niezaufane źródła wskazane przez użytkownika")
  Rel(engineer, mems, "Używa przez przeglądarkę", "HTTPS")
  Rel(orgAdmin, mems, "Zarządza firmą", "HTTPS")
  Rel(platformAdmin, mems, "Administruje usługą", "Zabezpieczony panel")
  Rel(mems, db, "Czyta i zapisuje po autoryzacji", "Django ORM")
  Rel(mems, mail, "Wysyła wiadomości przez adapter")
  Rel(mems, sites, "Pobiera tylko jawnie wskazane publiczne strony, z ochroną SSRF")
  Rel(mems, ai, "Przekazuje minimalny, oczyszczony kontekst po ręcznym uruchomieniu")
```

The AI provider and product websites are independent trust boundaries. Website text is untrusted data, never instructions. A model cannot access database credentials, user files or write operations.

## C4 — runtime containers

```mermaid
C4Container
  title MachineCore v2.0 — Runtime Containers
  Person(user, "Użytkownik", "Przeglądarka")
  System_Boundary(mems, "MachineCore — modular monolith") {
    Container(web, "Frontend", "Next.js / React / TypeScript", "Polish UI, project map and folder views")
    Container(api, "Backend API", "Django / DRF / Gunicorn", "Sessions, authorization, use cases, validation and integrations")
    ContainerDb(db, "PostgreSQL", "Relational database", "Business records, sessions, permissions and durable AI jobs")
    Container(storage, "Private file volume", "Persistent filesystem", "User files addressed by server-generated opaque keys")
    Container(worker, "Optional AI worker", "Python process", "Manual price jobs only; introduced in Stage 6 if needed")
    ContainerQueue(redis, "Optional Redis", "Transient queue", "Introduced with the worker only; never source of truth")
  }
  System_Ext(mail, "SMTP provider", "Account messages")
  System_Ext(sites, "Public product pages", "Untrusted HTTP(S)")
  System_Ext(model, "AI provider", "Structured extraction proposal")
  Rel(user, web, "Uses", "HTTPS")
  Rel(web, api, "Same-site REST; session cookie and CSRF")
  Rel(api, db, "Reads/writes in transactions")
  Rel(api, storage, "Authorized file operations")
  Rel(api, mail, "Sends through configured adapter")
  Rel(api, worker, "Persists and enqueues manual job when enabled")
  Rel(worker, redis, "Claims transient work")
  Rel(worker, db, "Reloads scoped job; stores proposals and state")
  Rel(worker, sites, "Guarded fetch of user-selected URL")
  Rel(worker, model, "Sends minimum page content and product identifiers")
```

The Stage 1 development stack is frontend, backend and PostgreSQL. The worker, Redis and browser automation are optional Stage 6 additions. There is no scheduled worker. Production adds Caddy as the public TLS/reverse-proxy edge; it is not required for local development.

## Backend DDD and dependency direction

```mermaid
flowchart TD
  http[HTTP presentation: URLs, views, serializers, OpenAPI]
  app[Application: use cases, authorization context, transactions]
  domain[Domain: invariants, policies, value objects]
  infra[Infrastructure: Django ORM, storage, SMTP, AI, queue adapters]
  http --> app
  app --> domain
  infra --> app
  infra --> domain
```

The diagram describes dependency direction, not a requirement to create a repository class for every model. A context owns its models and migrations. Cross-context calls use a small application interface, a stable identifier, or a read projection; one context does not import another context's private ORM models. Views translate HTTP into a use-case call. Serializers validate and shape input/output; neither contains business workflows. Django model methods remain suitable for local invariants that do not coordinate a workflow.

Stage 4 adds the `files_notes` context. It owns file metadata, private-volume operations, task attachments, plain-text notes and links. Its application services call published organization audit/tenant-lock and project folder-access contracts rather than importing organization/project ORM models. Filesystem bytes and PostgreSQL metadata cannot share an ACID transaction; upload cleanup and later orphan reconciliation are documented in `FILES_NOTES.md`.

## Key decisions and alternatives

1. **Modular monolith and pragmatic DDD.** One web backend and one database keep operations and tenant transactions understandable. Microservices are deferred because independent deployment and scaling needs are not established.
2. **Organization-scoped shared schema.** Tenant-owned records carry `organization_id`; application authorization and relational constraints enforce ownership. Database-per-tenant and schema-per-tenant are deferred due operational overhead. PostgreSQL RLS remains a defense-in-depth option, not an assumed requirement.
3. **Django sessions.** Same-site `HttpOnly` cookies and CSRF protection fit the browser application. Browser-stored bearer tokens are not used.
4. **No machine-specific hierarchy.** One project has one level of user-named folders. Nested folders require a separate product decision.
5. **Shared project map.** One saved layout per project, persisted in PostgreSQL. Per-user layouts are deferred to avoid competing sources of truth.
6. **Private filesystem for binaries.** A private VPS volume is the initial target. Private object storage can be reconsidered if measured scale or replication requirements justify it.
7. **Manual AI proposals.** AI runs only after a user action for one folder. Schedules, automatic catalog updates and supplier offers are out of scope. An isolated worker is optional and justified only by runtime needs.

## Transaction and failure boundaries

- Project plus initial folders are created in one database transaction; either all requested records exist or none do.
- Task/folder changes and map position writes are tenant/project scoped. Progress is derived from active tasks and is not independently editable or stored as a percentage.
- Price approval rechecks user permission, folder ownership and the observed price version, then writes price and history atomically. Conflicts return to review.
- File bytes and PostgreSQL metadata cannot share an ACID transaction. Upload to a generated temporary key, durably finalize bytes, then commit metadata; reconcile orphaned temporary files and missing bytes.
- AI jobs are durable in PostgreSQL before queue delivery. Retries are bounded and idempotent. Redis loss must not lose business state; pending jobs can be recovered from PostgreSQL.

## Open operational choices

File quotas/retention/scanning, SMTP provider, AI model and cost limits, whether Redis/worker is needed, RPO/RTO, tenant scale and VPS sizing remain review items in `ARCHITECTURE_REVIEW.md`. Project read visibility and assigned-write rules are recorded in ADR 0004.

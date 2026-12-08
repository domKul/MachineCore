# MachineCore — CI/CD, deployment, backup and recovery

Status: target plan for Hostinger VPS; production details such as domain, secrets, resource sizes and recovery objectives require operator configuration.

## Repository and CI/CD

- GitHub is the canonical remote. Each task uses its own branch and reviewable commit(s); protect the default branch and require PR plus checks before merge.
- GitHub Actions should run Python lint/type/unit/integration/API/security checks, frontend lint/type/unit/build/dependency checks, architecture checks, and Docker builds as relevant to the change.
- Use PostgreSQL service for integration tests. No live supplier-site dependency in CI.
- Pin action versions and dependencies; use least-privilege workflow permissions; do not expose production secrets to untrusted PRs.
- Publish immutable image tags by commit SHA. Production deploys only from approved protected-branch/tag artifacts after required checks.
- Separate build and deploy credentials. Record deployment revision and migration outcome.

## Compose topology

Production target: Caddy, Next.js frontend, Django/Gunicorn API, PostgreSQL, Redis, Celery worker, Celery Beat, and optionally a separately isolated Playwright worker. Private Docker network; persistent PostgreSQL and document volumes; health checks; structured logs; worker resource limits. Do not publish PostgreSQL or Redis ports publicly.

The current `docker-compose.yml` is local development only and binds application ports to loopback; it must not be used as a production deployment file. Frontend and backend Dockerfiles provide distinct development and production targets. Add the production Compose overlay with Caddy, HTTPS, production networks, secret handling and resource limits during production-readiness work, after domain and VPS settings are known. Run migrations once as an explicit controlled release job after backup/compatibility review, not automatically in every web container startup. Apply expand/contract migrations for changes that span versions.

## Release runbook (planned)

1. Confirm required CI checks pass for the exact release commit.
2. Review migration SQL/plan, lock and data backfill impact; verify recent database and file backups.
3. Build and identify immutable images; stage deployment where available.
4. Put compatible application version in service, run the one-off migration job, inspect output.
5. Deploy API, worker/Beat and frontend with health checks and smoke checks; watch logs/metrics.
6. If migration is backward-compatible, roll back application images as needed. For irreversible data transformations, stop and use the documented restore/forward-fix plan; do not assume image rollback reverses data.

## Backup and recovery

- Daily PostgreSQL backups and document-volume backups, encrypted and copied off the VPS.
- Coordinate database and file snapshots using a maintenance/quiesce window or manifest/checkpoint so restored metadata and bytes match.
- Define retention, encryption-key custody, access control, RPO/RTO and alert owner before production.
- Monitor backup completion and integrity. Regularly restore into an isolated environment, verify migrations, metadata/file checksums and application access, then record elapsed recovery time.
- Keep a written incident/restore runbook, including DNS/TLS, secrets, volumes, image revisions and order of service recovery.
- Redis is transient and can be rebuilt; scheduled/domain job state needed for correctness stays in PostgreSQL.

## Hostinger VPS hardening and operations

- Ubuntu security updates, SSH key-only administration, firewall, restricted ports, Docker updates and least-privilege service accounts.
- Caddy handles HTTPS and renewals; enforce secure headers and request/upload limits.
- External monitoring for uptime, disk space, volume growth, CPU/memory, queue depth, task failures, database health and backup age.
- Centralize logs with retention and redaction. Avoid storing secrets, full sensitive URLs or fetched pages.
- Capacity planning includes PostgreSQL, file volume, Playwright resource bounds, backup space and restore bandwidth.

## Rollback and recovery limitations

An application image rollback is safe only when schema changes remain backward compatible. Database/file consistency depends on the chosen backup mechanism and coordination procedure. RPO/RTO cannot be promised until measured in restore drills.

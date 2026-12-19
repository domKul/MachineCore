# MachineCore — deployment architecture for v2.0

Status: production Compose configuration is provided for the authorized clean VPS deployment. Local `docker-compose.yml` remains development only. Caddy and Django accept `machincore.tech` and the existing `185-170-198-164.sslip.io` address.

To activate the custom domain, point the apex A record at `185.170.198.164` in
the authoritative DNS zone. Remove any conflicting A or AAAA records for the
apex after verifying they are unused. Leave mail records unchanged. Caddy
obtains a TLS certificate once public DNS resolves to the VPS and ports 80
and 443 are reachable. Verify HTTPS before setting
`MACHINECORE_PUBLIC_URL=https://machincore.tech` in the protected
`.env.production` and recreating the backend. This URL is used in new emails
and QR codes. The old hostname remains available for existing links.

## Repository and CI/CD

- GitHub is the canonical remote. Use one focused branch per stage, reviewable commits and a pull request before merge.
- Protect `main` and require CI status checks; the workflow runs on pull requests to `main` and pushes to task branches.
- CI checks backend lint/Django/migration/tests on PostgreSQL, frontend lint/types/build, Compose validity and Docker builds. Add security and architecture tools as their decisions and test suites are implemented.
- Use least-privilege workflow permissions. Never expose production secrets to untrusted PRs. Pin application dependencies and review CI action updates.
- Build immutable release artifacts from approved commits. Production deployment follows required checks and a controlled migration/rollback procedure.

## Development and production topology

Development runs PostgreSQL, Django `runserver` and Next.js through Compose with application ports bound to loopback. Keep the database private to the Compose network. No production service or remote deployment is configured by default.

Production topology on a Linux VPS:

- Caddy public edge for TLS, HTTPS redirect, request/upload limits and routing.
- Next.js frontend and Django/Gunicorn API on a private Docker network.
- PostgreSQL with persistent volume and restricted administration access.
- Private persistent file volume mounted only where needed.
- Optional Redis and one bounded worker only for manual AI jobs if synchronous API processing is not sufficient. No Celery Beat, scheduled refresh or always-running browser service.

Use `docker-compose.prod.yml` with `Caddyfile` and a root-owned `.env.production` (`chmod 600`). The production Compose file only publishes Caddy's HTTP/HTTPS ports; PostgreSQL and Django stay on the private Docker network. Caddy obtains and renews the HTTPS certificate for the temporary DNS hostname. Configure the VPS provider firewall and host firewall to allow TCP 22, 80 and 443 (and UDP 443 for HTTP/3). Build the frontend with `INTERNAL_API_URL=http://backend:8000`; Next.js stores rewrites during build.

Use separate dev/prod configuration, health checks, resource bounds, structured logs with redaction, and secrets from environment/secret storage. Expose only required HTTP/HTTPS ports; never expose PostgreSQL or Redis to the public internet. Run migrations once as an explicit release action after backup and compatibility review, not at every web container start. Use expand/contract migrations when two application versions may overlap.

For a clean installation, apply migrations and explicitly run `python manage.py bootstrap_admin` with `MACHINECORE_ADMIN_EMAIL` and a strong `MACHINECORE_ADMIN_PASSWORD` supplied through the VPS secret store or a restricted environment file. The command creates only the first platform administrator and requires a password change at first login. Do not put these credentials in Git, command history, or deployment logs. After first login, the administrator can create organizations and provision users with temporary passwords; each provisioned user must replace the initial password before using any other API.

## Poczta SMTP

1. Wybierz dostawcę poczty transakcyjnej i zweryfikuj własną domenę nadawcy.
   Dodaj rekordy SPF i DKIM według instrukcji dostawcy oraz skonfiguruj DMARC.
2. W chronionym pliku `.env.production` ustaw wartości otrzymane od dostawcy.
   Przykład dla SMTP z TLS na porcie 587

   ```dotenv
   DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
   DEFAULT_FROM_EMAIL=MachineCore <noreply@twoja-domena.pl>
   DJANGO_EMAIL_HOST=smtp.twoj-dostawca.pl
   DJANGO_EMAIL_PORT=587
   DJANGO_EMAIL_USE_TLS=1
   DJANGO_EMAIL_HOST_USER=login-smtp
   DJANGO_EMAIL_HOST_PASSWORD=sekret-smtp
   ```

   Hasło SMTP przechowuj wyłącznie w magazynie sekretów lub chronionym pliku
   na VPS. Sprawdź, czy serwer może łączyć się z portem dostawcy.
3. Odtwórz kontener backendu z nowym środowiskiem. Sprawdź wysyłkę zaproszenia
   na własny adres i dostarczenie wiadomości. Upewnij się, że link wskazuje
   publiczny adres aplikacji w `FRONTEND_BASE_URL`.

Zaproszenia, weryfikacja adresu i reset hasła korzystają z konfiguracji poczty.
Bez SMTP domyślny backend wypisuje wiadomości do konsoli. Tworzenie konta
z hasłem tymczasowym wymaga skonfigurowanej poczty i blokuje backend konsolowy.
Przy błędzie wysyłki konto nie zostaje utworzone. Szczegóły opisuje ADR 0018.

## Release runbook

1. Confirm required CI checks pass on the exact approved commit. For the first clean deployment, review the exact task branch and use its immutable commit SHA.
2. Review migration plan, lock/backfill impact and rollback/forward-fix path.
3. Verify current database and file backups and identify immutable images. Before the first schema migration, create an empty-database backup; configure and verify an off-VPS encrypted backup destination before customer data is entered.
4. Deploy compatible app images, run the one-off migration, inspect output and health checks.
5. Smoke-check login, organization scope and critical read paths; observe errors, disk and resource usage.
6. Roll back application images only when schema remains backward compatible. For incompatible or irreversible data changes, stop and use the approved restore/forward-fix plan.

## Operations and limits

Configure monitoring for availability, database health, disk/file-volume growth, CPU/memory, error rate and backup age. If AI worker is enabled, monitor queue delay, stuck jobs, retry rate, API spend and egress denials. Keep logs free of credentials, full sensitive URLs and fetched page bodies. Define alert ownership and retention before production.

VPS provider, domain, capacity, SMTP provider, AI model, upload size/quota, antivirus service, and AI request/cost limits remain open decisions. Do not select operational values without measured need and owner approval.

See `BACKUP_RECOVERY.md` for coordinated database/file recovery. Production deployment and migrations are outside Stage 0 and Stage 1.

## Warehouse PDF reports

The backend image includes DejaVu Sans fonts for Polish PDF text. Reports are generated on demand from the active company. QR links use `FRONTEND_BASE_URL`, which must match the public MachineCore hostname. Changing that hostname requires retaining the old address or printing new labels. Audit reports require company administrator permissions.

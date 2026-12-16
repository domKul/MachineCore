# ADR 0012: Company archive and permanent deletion

## Decision

Platform administrators can archive, restore and permanently delete companies. Active companies appear in the company picker. Archived companies appear in a separate tab and cannot be opened until restored. Permanent deletion requires the exact company name and is available for both active and archived companies.

The platform administration use case locks the company and removes its data through the published purge interfaces of the files, catalog and project contexts. Each deletion batch checks the organization of cascading records. The database transaction rolls back if a protected or foreign record prevents deletion. Price history and company audit events are removed only as part of this explicit operation. A platform record retains the company identifier, actor and timestamp.

Private storage is removed after the database commit. Failed storage cleanup remains recorded and can be retried with `python manage.py retry_company_storage_cleanup`. User accounts remain available to their other companies. Backups retain their existing copies until the applicable retention period expires.

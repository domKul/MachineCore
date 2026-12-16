# MachineCore — backup and recovery plan

Status: Stage 0 recovery architecture accepted on 2026-12-09. Production backup is required before customer data is accepted. Exact retention, provider, RPO and RTO need operator approval before production deployment.

## Data to protect

- PostgreSQL database: accounts, tenant memberships, projects/folders/tasks, map positions, costs/history, file metadata, notes/links, AI job/result state, audit and preferences.
- Private file volume: uploaded user files referenced by PostgreSQL.
- Deployment material: approved Compose/configuration, image tags, migration history and encrypted secret-recovery procedure. Do not put secret values in backups that are accessible with the same credentials as application data.

Redis, if enabled for manual AI work, is transient and is not backed up as business state. Recover pending manual jobs from PostgreSQL.

## Backup cadence and consistency

Specification baseline is a daily backup of PostgreSQL and files, encrypted and stored off the primary VPS. A database snapshot and file snapshot must represent a coordinated point. Initial approach: pause/quiesce file mutations briefly or write a manifest/checkpoint and record completion markers for both backup components. Define behavior for uploads/deletes during the snapshot before production.

Use database-native consistent backup tooling and filesystem snapshots or a controlled file copy. Verify backup completion and checksums; alert on missing/old/incomplete copies. Keep encryption keys separate from the primary host and backups, with restricted recovery access.

## Retention and recovery objectives

RPO and RTO are not chosen in v2.0; do not promise numeric service objectives until scale and owner are known. Before production, approve:

- daily backup retention and any longer monthly/annual retention;
- acceptable data loss window (RPO) and restore time (RTO);
- offsite provider/region and encryption/key custody;
- file and database retention consistency, legal deletion and incident hold rules;
- notification and escalation owner for failed backup/restore.

## Restore runbook

1. Declare recovery event and stop writes to affected system.
2. Select a verified backup pair/manifest; validate checksums and required decryption keys.
3. Provision isolated PostgreSQL and private file volume; restore database and files to matching checkpoint.
4. Apply only migrations approved for the restored application version; do not blindly migrate to latest.
5. Run integrity checks: database availability, file existence/checksum sample or full reconciliation, tenant relationships, user access and health probes.
6. Start application privately, verify critical paths and access isolation, then redirect traffic only after owner sign-off.
7. Record recovery start/end, backup age, data loss, errors and measured RPO/RTO; preserve evidence for follow-up.

Never test restores on production volumes. Perform periodic restore drills in an isolated environment and update this procedure based on measured results. A successful backup job alone is not proof of recoverability.

## Permanent company deletion

Company deletion removes live tenant records and private storage. Existing backups may still contain the deleted data. Apply the approved retention policy and reconcile company purge records before exposing a restored system. Run `python manage.py retry_company_storage_cleanup` to retry any pending private storage removals after a failed cleanup.

For permanent project deletion, retry pending file cleanup with `python manage.py retry_project_storage_cleanup`. Existing backups may retain deleted project data until their retention period expires.

# ADR 0013: Project lifecycle and selection

## Decision

Projects are listed in creation order, oldest first. The sidebar places archived projects in a separate expandable section below active projects. The minus button beside the create button enables selection of multiple projects for archive, restore or permanent deletion.

Company owners and administrators can permanently delete projects. Assigned project managers can archive and restore their projects. Permanent deletion requires explicit confirmation and removes project content, files and project price history. Organization catalog components and user accounts remain available.

The platform administration use case validates the organization and permissions, locks the selected projects and performs the database changes in one transaction. File cleanup follows the commit. Pending cleanup is recorded and can be retried with `python manage.py retry_project_storage_cleanup`. Existing backups follow their retention policy.

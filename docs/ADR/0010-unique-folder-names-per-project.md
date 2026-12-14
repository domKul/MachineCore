# ADR-0010: Unique folder names per project

- **Status:** Accepted
- **Date:** 2026-12-14
- **Context:** The product owner requires folder names to be unique so similarly named folders cannot be confused in the map, navigation tree or folder links.
- **Decision:** Folder names are unique case-insensitively within one project, after trimming whitespace at the start and end. The rule applies across the complete recursive tree and includes archived folders. Different projects may reuse a name. The Project Workspace application validates creation and renames, and PostgreSQL enforces the same rule with a unique expression constraint. A data migration keeps the oldest duplicate unchanged and adds a numeric suffix to later duplicates; folder IDs and their contents remain unchanged.
- **Consequences:** Creating or renaming a folder to a name already used in its project returns a Polish validation error. Existing duplicate folders retain their IDs, tasks and content but may receive a suffix during migration. Folder uniqueness is project-scoped and does not depend on parentage.

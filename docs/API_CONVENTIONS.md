# MachineCore — API conventions

Status: Stage 0 API contract baseline accepted on 2026-12-09. REST endpoints use `/api/v1/`; health probes remain outside the authenticated API. The OpenAPI schema is the API source of truth once endpoints are implemented.

## Authentication and request context

- Browser authentication uses same-site Django sessions. Mutating requests require CSRF token/header. Never return session tokens in JSON or require browser `localStorage`.
- JSON uses UTF-8. Date/time values are ISO 8601 UTC; display localization is `pl-PL`/`Europe/Warsaw`.
- Organization selection may be represented in a route/header, but is only a selector. Backend verifies active membership and role for each request.
- Project/folder resource IDs never replace organization/project authorization. Do not accept client-settable author, tenant, approval, audit or calculated-progress fields.
- Correlation/request ID is generated or validated by backend and included in structured logs and error responses.

## Resource shape and workflows

Use stable resource IDs, explicit names and timestamps, consistent pagination, filtering and ordering. Use `POST` to create, `GET` to read, `PATCH` for partial updates, and explicit action endpoints for state transitions that carry business meaning.

Proposed resource groups:

- `/api/v1/me`, `/api/v1/organizations`, `/api/v1/organizations/{org_id}/members`, `/invitations`, `/switch`
- `/api/v1/projects`, `/api/v1/projects/{project_id}`, `/folders`, `/tasks`, `/map-layout`
- `/api/v1/folders/{folder_id}/components`, `/api/v1/components`, `/price-history`
- `/api/v1/folders/{folder_id}/files`, `/notes`, `/links`
- `/api/v1/folders/{folder_id}/price-update-jobs`, `/api/v1/price-update-jobs/{job_id}`, `/results/{result_id}/approve`

Exact route nesting follows the authorization boundary and OpenAPI review; avoid deeply nested URLs that duplicate identifiers. Project creation with initial folders is one request and one transaction, for example:

```json
{
  "name": "Modernizacja linii 174",
  "description": "",
  "folders": [
    {"name": "Przygotowanie", "description": ""},
    {"name": "Elektryka", "description": ""}
  ]
}
```

The server derives the organization from the verified request context; it validates all folders and saves the project/folders together. Map positions are persisted through a project-scoped layout endpoint, not browser storage.

Stage 3 project workspace endpoints are rooted at `/api/v1/projects/`. `GET` lists active company projects; `?include_archived=true` includes archived records. `POST` creates a project and optional initial folders atomically. Project detail returns active folders, derived task progress, shared map positions and caller capabilities. Project archive, folder archive, task completion and task archive use explicit action endpoints. Folder task lists are rooted at `/api/v1/projects/folders/{folder_id}/tasks/`; task writes are scoped through the folder's verified project and organization. Map layout `PUT` accepts node coordinates only; arbitrary edges and tenant/project IDs are not client writable. Project members can be assigned only by company owners/admins and only within the selected organization.

Stage 4 file/note/link endpoints are rooted at `/api/v1/folders/{folder_id}/files|notes|links/` and `/api/v1/files|notes|links/{id}/`. Upload uses multipart form data; download and preview stream only after session and folder authorization. File preview is limited to PNG, JPEG, WebP, PDF and UTF-8 plain text/CSV; other content is forced to attachment with an octet-stream type. `POST /api/v1/files/{file_id}/move/` changes folder only within the same company and requires write access at both ends. File task attachments are valid only when the task and file share the same folder. Link URLs accept HTTP/HTTPS and are never fetched by the application. Note bodies are plain text.

Stage 5 catalog endpoints use `/api/v1/components/` for the active organization's catalog and `/api/v1/folders/{folder_id}/components/` for folder rows. Catalog listing supports `q`, `include_archived`, and bounded `limit`/`offset` pagination (default 50, maximum 100). Any active company member may read; only company owners/admins may create, edit or archive catalog entries. Folder rows and their price history are scoped through the verified folder/project access contract; assigned project editors/managers may edit when permitted by that contract. `GET /api/v1/components/{id}/price-history/` and `/api/v1/folder-components/{id}/price-history/` return immutable price records. A folder row snapshots its unit price, currency and tax basis on creation. Totals are grouped by currency, tax basis and exact unit label; units are not converted or implicitly combined. Product/photo/documentation URLs are HTTP/HTTPS references and are not fetched by the server.

## Validation and errors

Use a stable error envelope with a machine-readable code, safe message and optional field errors:

```json
{
  "error": {
    "code": "permission_denied",
    "message": "Nie masz uprawnień do tej operacji.",
    "fields": {},
    "request_id": "..."
  }
}
```

Do not disclose whether a foreign tenant object exists. Use consistent 404/403 behavior by endpoint policy. Validation errors identify fields without returning secrets or raw page content. Handle stale price versions as a conflict requiring review. Use `409 Conflict` for optimistic concurrency and idempotency conflicts where the client can recover.

## Pagination and concurrency

- Paginate list endpoints with documented page size, stable ordering and filters restricted to allowed fields.
- Prevent unbounded queries and bulk actions. Enforce server-side limits on page size, task count for a create operation, file size/quota and AI jobs per folder.
- Use a version/ETag or updated timestamp for concurrent map/price changes where lost updates are possible. A stale price proposal must not overwrite a newer manual price.
- Make manual job requests idempotent for a defined window; return the existing job for duplicate request keys rather than creating duplicate work.

## Security and schema discipline

Serializers validate transport shape and primitive constraints. Application use cases enforce workflows, permissions and cross-record rules. OpenAPI describes only supported inputs/outputs; never expose private storage keys, secrets, internal exception text, or writable fields for derived values. Every relation is rechecked against organization and project scope on write.

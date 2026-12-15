# Files, notes and links

Stage 4 implements the `files_notes` bounded context inside the modular monolith. It owns file metadata, task attachments, plain-text notes, links and filesystem storage operations. It uses organization identity/audit contracts and the Project Workspace folder access contract; it does not import Project Workspace ORM models in its application layer. Folder and project identifiers remain stable references in the data model.

## Local storage and provisional limits

Docker Compose mounts the named `file_data` volume at `/var/lib/machinecore/files`. Local development defaults are configurable with `FILE_STORAGE_ROOT`, `FILE_MAX_UPLOAD_BYTES` (100 MiB) and `ORGANIZATION_FILE_QUOTA_BYTES` (10 GiB). These are local test defaults only, not production policy. VPS storage, production size/quota limits, malware scanning, backups and retention remain open for the final operational stage.

Each upload streams into an unpredictable temporary file inside the tenant directory, calculates size and SHA-256, flushes it, then atomically renames it to a random key before saving metadata. A metadata or audit failure removes the newly stored bytes. Only generated keys form disk paths. The original filename is metadata and is sanitized; the declared MIME type is recorded but never trusted for serving. Files are not executed or unpacked.

Files use MIME-by-signature detection for PNG, JPEG, WebP and PDF. UTF-8 TXT/CSV is served as plain text. DOCX/XLSX are recognized only when both the ZIP signature and filename extension match, then the preview parser verifies their required Office package parts. They are rendered as static, escaped HTML: Word paragraphs and table text are shown, and spreadsheets show cached cell values without evaluating formulas. Office archives and XML parts have entry-count, expanded-size and XML-size limits; DTD/entity declarations are rejected. Office, image and text previews render in a modal sandboxed frame with `nosniff`, no external resources and a restrictive CSP. PDF uses Chrome's built-in viewer, so the preview frame and response do not set sandbox restrictions that block it; the response is framed only by this same origin using `X-Frame-Options: SAMEORIGIN` and `frame-ancestors 'self'`. Unsupported or malformed documents remain downloadable, and malformed/oversized DOCX/XLSX files show an in-frame explanation instead of being opened inline.

Every file list, upload, update, move, attachment, preview and download resolves an active organization and checks read/write access through the folder contract. A move requires source and destination write access within the same company; attached files must be detached first. A task attachment must reference a task in the file's folder and project. A task role does not grant broader file access.

Delete is a soft-delete state transition for the local testing stage. It hides the record, removes task attachments and records an audit event, but retains bytes until the production retention and cleanup procedure is approved. This prevents a test delete from making an unreviewed irreversible retention decision. Storage usage counts retained bytes, including soft-deleted files.

Notes store plain text and are rendered as text, never as HTML. Links accept HTTP/HTTPS only, are opened by the browser with `noopener noreferrer`, and never trigger a server-side request.

## Endpoints

- `GET/POST /api/v1/folders/{folder_id}/files/`
- `GET/PATCH/DELETE /api/v1/files/{file_id}/`
- `GET /api/v1/files/{file_id}/preview/` and `/download/`
- `POST /api/v1/files/{file_id}/move/`
- `POST /api/v1/files/{file_id}/attachments/` and `DELETE /api/v1/files/{file_id}/attachments/{task_id}/`
- `GET/POST /api/v1/folders/{folder_id}/notes/`; `PATCH/DELETE /api/v1/notes/{note_id}/`
- `GET/POST /api/v1/folders/{folder_id}/links/`; `PATCH/DELETE /api/v1/links/{link_id}/`

## Acceptance and failure handling

Backend tests cover scoped access, metadata/bytes, upload limits, orphan cleanup on failed metadata/audit writes, preview/download headers, same-folder task attachment, file move restrictions, plain-text notes, safe link schemes, role access and cross-tenant denial. Docker volume persistence is the local durability boundary. A filesystem/DB crash between atomic file placement and metadata commit can still leave an orphan; production needs a reconciliation command, malware scanning decision, backup coordination and retention cleanup before customer use.

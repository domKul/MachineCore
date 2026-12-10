# ADR-0008: Folder colors and stable map-save status

- Status: Accepted
- Date: 2026-12-10
- Context: Project Workspace in MachineCore v2.0

## Context

The product owner requested distinct colors for folders and a compact map-save signal. The previous conditional text status was rendered above the canvas, temporarily changing page height during a save. Folder appearance was derived only from task progress, so users could not distinguish folders independently of completion.

## Decision

- A folder stores one color selected from a fixed, accessible palette. The same color appears on map nodes and connectors, project folder cards, navigation tree entries, and the folder view.
- Initial project folder creation and later folder create/update accept only supported palette values. Existing folders receive the default blue value through a schema migration.
- The map save state is shown in a permanently allocated small indicator outside the canvas: yellow while saving, green after success, and red on failure. No conditional text is inserted above the map.

## Consequences

Project Workspace owns color validation and persistence. User-facing forms share one palette component. Status text is available to assistive technology through the indicator label. Folder progress remains explicitly labeled and does not rely on the selected folder color.

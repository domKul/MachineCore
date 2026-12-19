# MachineCore — UX structure for v2.0

Status: Stage 0 interaction baseline approved on 2026-12-09. Desktop browser is primary, tablet/phone supported. User-facing text is Polish (`pl-PL`); controls are keyboard accessible and expose loading, empty, error and success states.

## App shell

```text
┌────────────────────┬─────────────────────────────────────────────┐
│ MEMS   Firma ▾     │ Breadcrumb / current view                    │
│                    ├─────────────────────────────────────────────┤
│ Projekty           │                                             │
│  + Nowy projekt    │           Główny obszar                      │
│  Projekt A         │                                             │
│   Folder 1         │                                             │
│   Folder 2         │                                             │
│  Projekt B         │                                             │
│ Katalog komponentów│                                             │
│                    │                                             │
│ Ustawienia         │                                             │
│ Moje konto         │                                             │
└────────────────────┴─────────────────────────────────────────────┘
```

The left navigation stays fixed on desktop. The active company is shown as a logo or initial and company name; its picker opens a compact list of available companies. The project list remains visible while the picker opens and updates immediately after switching companies, without a page reload. Selecting a project opens its map and expands its folder links. Every folder with children has its own chevron to collapse or expand just that branch without changing the open view; clicking the folder name opens its content. Refresh the affected project's folder tree immediately after folder creation, rename, archive or restore so the sidebar stays in sync without a page reload. The settings and account area stays pinned to the bottom of the sidebar while the project tree scrolls independently. Do not show tasks, files or components in the navigation tree. On narrow screens the sidebar collapses into an accessible drawer. Settings and account menus open upward when placed at the bottom. Platform administrators can create companies with a private logo and archive or restore them; archived company data remains retained.

The company creation form is collapsed by default and opens from the “Utwórz firmę” button. It closes after successful creation and retains entered values when manually collapsed.

## Project map

Use `@xyflow/react` as a mind-map canvas, not a Gantt chart or task dependency graph. Center a project node, connect it to each root folder, connect child folders to their parent node, and do not permit arbitrary user-created edges.

```mermaid
flowchart LR
  subgraph canvas[Project map — shared layout]
    A[Folder: Przygotowanie<br/>100% · 5/5]
    P((Project<br/>64% · 16/25 tasks))
    B[Folder: Elektryka<br/>60% · 3/5]
    C[Folder: Dokumentacja<br/>0% · 0/0]
    A --- P
    P --- B
    P --- C
  end
```

Project node shows name, project progress and completed/total active tasks. Folder nodes show name, shortened description, progress, completed/total count, progress bar and a textual status. Each folder has a user-selected palette color shown on its node, connector, sidebar link and folder view. Status remains textual so it is readable independently of the chosen color. Empty folders show `0%` and `Brak zadań`. Support drag, zoom, pan and fit-to-view. Save a shared project layout in PostgreSQL for authorized editors without reloading the workspace after a drag. Keep a fixed status dot outside the map canvas: yellow while saving, green when saved and red on failure. Clicking a folder node expands its active task checklist on the map; authorized editors can complete or reopen a task there. The selected-folder actions open its full view or archive it with confirmation. Project managers can show archived folders below the active folder list and restore an archived subtree. Nodes remain movable in view mode. The explicit edit mode reveals folder creation actions; selecting a folder lets the user create a child, and the new-folder dialog also has a parent-folder selector. A new folder receives an initial non-overlapping node and connector to its parent or the project. Archiving hides the full descendant subtree from the active map while retaining it for restoration.

## Create project and folders

1. User chooses `+ Nowy projekt`.
2. Form asks for required project name and optional description.
3. User can add zero or more folder rows with required names, optional descriptions and an optional parent selected from earlier rows. Do not force industry templates or predefined categories.
4. Client shows validation; server revalidates organization permission and all fields.
5. Backend creates project and initial folders atomically and assigns initial map positions.
6. On success, open the project map; expanded folder links appear in navigation. On failure, preserve entered form values and show a Polish error.

Folder editing, ordering and archiving are available from the project. Folders can be nested to any depth. Archiving a folder archives all descendants; restoring that folder restores the subtree.

## Folder view

Breadcrumb: `Firma / Projekt / Folder`. Use the persistent sidebar tree for folder navigation instead of duplicating a second folder rail inside the page. Tabs are identical in all folders: **Zadania | Komponenty | Pliki | Notatki**.

- **Zadania:** display tasks as compact spreadsheet-style rows. Each row is collapsed by default and shows only its topic; expanding it reveals the description, completion control, attachments and actions. Support complete/reopen, edit, archive and delete with confirmation; upload or attach files directly from each task row. Keep project and folder descriptions collapsed until requested. On map nodes, reveal full descriptions in an overlay so node positions and map layout do not change. Wrap long descriptions so they remain readable without horizontal scrolling. Progress counts tasks only.
- **Komponenty:** organization catalog selection/create, quantity, unit, folder price, value, product link and price history. Show currency/tax basis and missing prices clearly. `Zaktualizuj ceny AI` explicitly starts a reviewable job for this folder; no background update on link entry.
- **Pliki:** drag/drop or file chooser, upload progress, name/type/size/description/author/date. Clicking **Podgląd** opens a modal without downloading the original. Safely preview PDF, PNG/JPEG/WebP, UTF-8 TXT/CSV, DOCX and XLSX; show Office text and cached spreadsheet values only. Other formats remain downloads.
- **Notatki:** plain-text notes and described links. Render user content safely.

## Accessibility and feedback

All map actions have keyboard equivalents and visible focus. Do not communicate task status with color alone. Dialogs trap/restore focus appropriately. Use clear Polish empty, loading, partial-failure, permission and stale-price states. Show confirmation before destructive user actions. Theme may be light/dark; persist the user preference in PostgreSQL only after the preference model is available.

Company management shows active companies and archived companies in separate tabs. Platform administrators can archive an active company or permanently delete it after entering its name. Archived companies can be restored or permanently deleted. Creating a project updates the sidebar and project list immediately.

The project sidebar lists active projects in creation order and places archived projects in an expandable section below them. The minus button next to the plus enables checkboxes for selecting projects. Selection offers archive, restore or permanent deletion based on the user's permissions.

## Mobile entry

After login and any mandatory password change, a coarse primary pointer or viewport up to 760 CSS pixels opens /app/mode. Other browsers enter /app. This is a presentation preference only. The choice is per login. Use Moje konto → Zmień tryb in the full workspace or Zmień tryb in the warehouse header to return without signing out.

Magazyn lists active catalog parts for the current company. Change companies in Strona. Each part has a generated ten digit warehouse number and a stock count in pieces. Search accepts the warehouse number. Open a part or scan its QR code to choose **Dodaj sztuki** or **Odejmij sztuki**, enter a whole quantity and confirm. Company administrators can adjust stock. The initial count is zero until entered. The camera requires HTTPS and browser permission.

The catalog lists part names in compact rows. Expanding a row reveals its data, stock and actions. Opening another row closes the previous one. The scanner is available on devices with a coarse primary pointer. **Pobierz QR** downloads a 1024 pixel PNG named after the part. The warehouse detail also supports printing a shelf label. Old UUID labels continue to open the corresponding part after login. Archived parts are unavailable in Magazyn until restored.

Printed labels depend on the MachineCore hostname remaining available. If the hostname changes, retain the old hostname or reprint labels.

When a user has one active company and no current selection, entering Magazyn or opening a part from a QR label selects that company automatically. With several companies, the current selection is retained and users can choose another in Strona.

The catalog offers **Wszystkie QR · PDF** for printable labels, including archived parts marked as such. **Tryb audytowy** lets company administrators download the stock movement history with timestamps, quantities, previous and new counts, and the actor. **Inwentaryzacja · PDF** lists all parts with their manufacturer number, warehouse ID, stock count and archive status. Other company members can download inventory and QR labels.

## Źródło komponentu w folderze

Przy tworzeniu części w katalogu pole „Stan początkowy (szt.)” pozwala wpisać
liczbę dostępnych sztuk. Dodatni stan początkowy jest zapisywany w audycie.

Formularz dodawania komponentu pozwala wybrać pobranie ze stanu magazynowego
lub inną pozycję katalogową bez zmiany stanu. Przy pobraniu lista pokazuje
numery i dostępne sztuki. Zmiana ilości i usunięcie pozycji aktualizują stan.

## Logowanie na telefonie

Formularz logowania jest wyświetlany nad pomniejszoną ilustracją projektu.
Opcja „Zapamiętaj logowanie” utrzymuje sesję po zamknięciu przeglądarki
przez maksymalnie 14 dni w domyślnej konfiguracji.
Po udanym logowaniu z zaznaczoną opcją adres e-mail pojawia się przy kolejnym
logowaniu w tej przeglądarce. Odznaczenie usuwa zapamiętany adres.

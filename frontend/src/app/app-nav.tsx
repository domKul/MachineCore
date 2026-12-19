"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { BrandMark } from "@/components/brand-mark";
import { OrganizationMark } from "@/components/organization-mark";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { ORGANIZATION_CHANGED_EVENT, notifyOrganizationChanged } from "@/lib/organization-events";
import { notifyProjectsChanged, PROJECTS_CHANGED_EVENT, PROJECT_TREE_REFRESH_EVENT } from "@/lib/project-tree-events";
import { ProjectCreateModal } from "@/app/app/projects/project-create-modal";

export type AppUser = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_platform_admin: boolean;
  must_change_password: boolean;
};

type Organization = { id: string; name: string; role: string; is_active: boolean; logo_url: string };
type Project = { id: string; name: string; is_archived: boolean; permissions: { manage_lifecycle: boolean; delete_project: boolean } };
type Folder = { id: string; name: string; color: string; progress_percent: number; is_archived: boolean; parent_folder_id: string | null };

type OrganizationList = { active_organization_id: string | null; organizations: Organization[] };
const PROJECT_TREE_STATE_SESSION_KEY = "machinecore:project-tree-expansion";

function readSessionExpandedFolders(organizationId: string): Record<string, boolean> {
  try {
    const stored = window.sessionStorage.getItem(PROJECT_TREE_STATE_SESSION_KEY);
    if (!stored) return {};
    const parsed: unknown = JSON.parse(stored);
    if (!parsed || typeof parsed !== "object") return {};
    const state = parsed as { organizationId?: unknown; folders?: unknown };
    if (state.organizationId !== organizationId || !state.folders || typeof state.folders !== "object" || Array.isArray(state.folders)) return {};
    const folders: Record<string, boolean> = {};
    for (const [folderId, expanded] of Object.entries(state.folders)) {
      if (typeof expanded === "boolean") folders[folderId] = expanded;
    }
    return folders;
  } catch {
    return {};
  }
}

function writeSessionExpandedFolders(organizationId: string, folders: Record<string, boolean>) {
  try {
    window.sessionStorage.setItem(
      PROJECT_TREE_STATE_SESSION_KEY,
      JSON.stringify({ organizationId, folders }),
    );
  } catch {
    // Keep tree navigation usable when session storage is unavailable.
  }
}

function roleLabel(role?: string) {
  if (role === "owner") return "Administrator firmy";
  return "Członek firmy";
}

function SidebarFolders({
  folders,
  projectId,
  parentId = null,
  depth = 0,
  pathname,
  onSelect,
  expandedFolders,
  onToggleFolder,
}: {
  folders: Folder[];
  projectId: string;
  parentId?: string | null;
  depth?: number;
  pathname: string;
  onSelect: () => void;
  expandedFolders: Record<string, boolean>;
  onToggleFolder: (folderId: string) => void;
}) {
  const children = folders.filter((folder) => folder.parent_folder_id === parentId);
  return <>{children.map((folder) => {
    const hasChildren = folders.some((item) => item.parent_folder_id === folder.id);
    const expanded = expandedFolders[folder.id] ?? false;
    return <div className="sidebar-folder-branch" key={folder.id}>
      <div className="sidebar-folder-row" style={{ marginLeft: depth * 14 }}>
        {hasChildren ? <button
          aria-label={`${expanded ? "Zwiń" : "Rozwiń"} podfoldery ${folder.name}`}
          aria-expanded={expanded}
          className="sidebar-expand-button sidebar-folder-expand-button"
          onClick={() => onToggleFolder(folder.id)}
          type="button"
        ><span className={`sidebar-chevron${expanded ? " is-open" : ""}`} /></button> : <span className="sidebar-expand-spacer" />}
        <Link
          className={pathname === `/app/projects/${projectId}/folders/${folder.id}` ? "is-active" : ""}
          href={`/app/projects/${projectId}/folders/${folder.id}`}
          onClick={onSelect}
        ><span className="sidebar-folder-glyph" aria-hidden="true" style={{ color: folder.color }} /><span>{folder.name}</span></Link>
      </div>
      {hasChildren && expanded && <div className="sidebar-folder-children"><SidebarFolders folders={folders} parentId={folder.id} depth={depth + 1} projectId={projectId} pathname={pathname} onSelect={onSelect} expandedFolders={expandedFolders} onToggleFolder={onToggleFolder} /></div>}
    </div>;
  })}</>;
}

export function AppNav({ user }: { user: AppUser }) {
  const router = useRouter();
  const pathname = usePathname();
  const [organizations, setOrganizations] = useState<Organization[]>([]);
  const [activeOrganizationId, setActiveOrganizationId] = useState<string | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [projectFolders, setProjectFolders] = useState<Record<string, Folder[]>>({});
  const [expandedProjects, setExpandedProjects] = useState<Record<string, boolean>>({});
  const [expandedFolders, setExpandedFolders] = useState<Record<string, boolean>>({});
  const [expandedFoldersOrganizationId, setExpandedFoldersOrganizationId] = useState<string | null>(null);
  const [companyMenuOpen, setCompanyMenuOpen] = useState(false);
  const [switchingOrganization, setSwitchingOrganization] = useState(false);
  const [loadingProjects, setLoadingProjects] = useState(true);
  const [loadingFolders, setLoadingFolders] = useState<Record<string, boolean>>({});
  const [archivedProjectsOpen, setArchivedProjectsOpen] = useState(false);
  const [projectSelectionMode, setProjectSelectionMode] = useState(false);
  const [selectedProjectIds, setSelectedProjectIds] = useState<string[]>([]);
  const [changingProjects, setChangingProjects] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [projectModalOpen, setProjectModalOpen] = useState(false);
  const [error, setError] = useState("");
  const projectFoldersRef = useRef<Record<string, Folder[]>>({});
  const folderRequestVersions = useRef<Record<string, number>>({});
  const projectRequestVersion = useRef(0);
  const organizationRequestVersion = useRef(0);
  const companyMenuRef = useRef<HTMLDivElement>(null);
  const activeOrganization = organizations.find((organization) => organization.id === activeOrganizationId);
  const canCreateProject = activeOrganization?.role === "owner";

  const loadProjects = useCallback(async () => {
    const requestVersion = ++projectRequestVersion.current;
    if (!activeOrganizationId) {
      setProjects([]);
      setLoadingProjects(false);
      return;
    }
    try {
      const result = await apiRequest<{ projects: Project[] }>(
        "/api/v1/projects/?include_archived=true",
      );
      if (projectRequestVersion.current === requestVersion) setProjects(result.projects);
    } catch (requestError) {
      if (projectRequestVersion.current === requestVersion) setError(apiErrorMessage(requestError));
    } finally {
      if (projectRequestVersion.current === requestVersion) setLoadingProjects(false);
    }
  }, [activeOrganizationId]);

  const refreshOrganizationScope = useCallback(async () => {
    const organizationVersion = ++organizationRequestVersion.current;
    try {
      const result = await apiRequest<OrganizationList>("/api/v1/organizations/");
      if (organizationRequestVersion.current !== organizationVersion) return;
      setOrganizations(result.organizations);
      setActiveOrganizationId(result.active_organization_id);
      setExpandedFoldersOrganizationId(result.active_organization_id);
      setExpandedFolders(
        result.active_organization_id ? readSessionExpandedFolders(result.active_organization_id) : {},
      );
      const requestVersion = ++projectRequestVersion.current;
      if (!result.active_organization_id) {
        setProjects([]);
        setLoadingProjects(false);
        return;
      }
      setLoadingProjects(true);
      const projectResult = await apiRequest<{ projects: Project[] }>("/api/v1/projects/?include_archived=true");
      if (projectRequestVersion.current === requestVersion) setProjects(projectResult.projects);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setLoadingProjects(false);
    }
  }, []);

  useEffect(() => {
    if (user.must_change_password) return;
    const timer = window.setTimeout(() => void refreshOrganizationScope(), 0);
    function organizationChanged() {
      void refreshOrganizationScope();
    }
    window.addEventListener(ORGANIZATION_CHANGED_EVENT, organizationChanged);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener(ORGANIZATION_CHANGED_EVENT, organizationChanged);
    };
  }, [refreshOrganizationScope, user.must_change_password]);

  useEffect(() => {
    if (!companyMenuOpen) return;
    function dismiss(event: PointerEvent) {
      if (!companyMenuRef.current?.contains(event.target as Node)) setCompanyMenuOpen(false);
    }
    function escape(event: KeyboardEvent) {
      if (event.key === "Escape") setCompanyMenuOpen(false);
    }
    window.addEventListener("pointerdown", dismiss);
    window.addEventListener("keydown", escape);
    return () => {
      window.removeEventListener("pointerdown", dismiss);
      window.removeEventListener("keydown", escape);
    };
  }, [companyMenuOpen]);

  useEffect(() => {
    if (!activeOrganizationId || expandedFoldersOrganizationId !== activeOrganizationId) return;
    writeSessionExpandedFolders(activeOrganizationId, expandedFolders);
  }, [activeOrganizationId, expandedFolders, expandedFoldersOrganizationId]);

  const loadFolders = useCallback(async (projectId: string, force = false) => {
    if (!force && projectFoldersRef.current[projectId]) return;
    const requestVersion = (folderRequestVersions.current[projectId] ?? 0) + 1;
    folderRequestVersions.current[projectId] = requestVersion;
    setLoadingFolders((current) => ({ ...current, [projectId]: true }));
    try {
      const result = await apiRequest<{ folders: Folder[] }>(`/api/v1/projects/${projectId}/`);
      if (folderRequestVersions.current[projectId] === requestVersion) {
        projectFoldersRef.current[projectId] = result.folders;
        setProjectFolders((current) => ({ ...current, [projectId]: result.folders }));
      }
    } catch (requestError) {
      if (folderRequestVersions.current[projectId] === requestVersion) {
        setError(apiErrorMessage(requestError));
      }
    } finally {
      if (folderRequestVersions.current[projectId] === requestVersion) {
        setLoadingFolders((current) => ({ ...current, [projectId]: false }));
      }
    }
  }, []);

  useEffect(() => {
    function projectsChanged() { void loadProjects(); }
    window.addEventListener(PROJECTS_CHANGED_EVENT, projectsChanged);
    return () => window.removeEventListener(PROJECTS_CHANGED_EVENT, projectsChanged);
  }, [loadProjects]);

  useEffect(() => {
    function refreshProjectTree(event: Event) {
      const projectId = (event as CustomEvent<{ projectId?: string }>).detail?.projectId;
      if (projectId) void loadFolders(projectId, true);
    }
    window.addEventListener(PROJECT_TREE_REFRESH_EVENT, refreshProjectTree);
    return () => window.removeEventListener(PROJECT_TREE_REFRESH_EVENT, refreshProjectTree);
  }, [loadFolders]);

  const routeProjectId = useMemo(() => {
    const match = pathname.match(/^\/app\/projects\/([0-9a-f-]{36})(?:\/|$)/i);
    return match?.[1] ?? null;
  }, [pathname]);

  useEffect(() => {
    if (!routeProjectId) return;
    const timer = window.setTimeout(() => {
      setExpandedProjects((current) => ({ ...current, [routeProjectId]: true }));
      void loadFolders(routeProjectId);
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadFolders, routeProjectId]);

  async function switchOrganization(organizationId: string) {
    if (organizationId === activeOrganizationId) { setCompanyMenuOpen(false); return; }
    if (!organizationId || switchingOrganization) return;
    setError("");
    setSwitchingOrganization(true);
    try {
      await apiRequest("/api/v1/organizations/switch/", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
      setExpandedProjects({});
      setProjectSelectionMode(false);
      setSelectedProjectIds([]);
      setArchivedProjectsOpen(false);
      setProjectFolders({});
      projectFoldersRef.current = {};
      folderRequestVersions.current = {};
      projectRequestVersion.current += 1;
      setLoadingFolders({});
      setLoadingProjects(true);
      setProjects([]);
      setExpandedFoldersOrganizationId(organizationId);
      setExpandedFolders({});
      try {
        window.sessionStorage.removeItem(PROJECT_TREE_STATE_SESSION_KEY);
      } catch {
        // The in-memory tree still resets when session storage is unavailable.
      }
      setCompanyMenuOpen(false);
      setMobileOpen(false);
      notifyOrganizationChanged();
      router.push("/app/projects");
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setSwitchingOrganization(false);
    }
  }

  async function toggleProject(projectId: string) {
    const expand = !expandedProjects[projectId];
    setExpandedProjects((current) => ({ ...current, [projectId]: expand }));
    if (expand) await loadFolders(projectId);
  }

  function toggleProjectSelection(projectId: string) {
    setSelectedProjectIds((current) => current.includes(projectId)
      ? current.filter((id) => id !== projectId) : [...current, projectId]);
  }

  async function changeSelectedProjects(action: "archive" | "restore" | "delete") {
    if (!selectedProjectIds.length || changingProjects) return;
    let confirmation: string | undefined;
    if (action === "delete") {
      confirmation = window.prompt("Trwałe usunięcie projektów i ich danych jest nieodwracalne. Wpisz USUŃ, aby potwierdzić.") ?? undefined;
      if (confirmation !== "USUŃ") return;
    } else if (action === "archive" && !window.confirm("Zarchiwizować wybrane projekty?")) return;
    setChangingProjects(true);
    setError("");
    try {
      await apiRequest("/api/v1/projects/lifecycle/", {
        method: "POST", body: JSON.stringify({ project_ids: selectedProjectIds, action, ...(confirmation ? { confirmation } : {}) }),
      });
      if (action === "archive") setArchivedProjectsOpen(true);
      setSelectedProjectIds([]);
      setProjectSelectionMode(false);
      notifyProjectsChanged();
      if (routeProjectId && selectedProjectIds.includes(routeProjectId)) router.push("/app/projects");
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setChangingProjects(false); }
  }

  function renderProject(project: Project) {
    const expanded = !!expandedProjects[project.id];
    const folders = (projectFolders[project.id] ?? []).filter((folder) => !folder.is_archived);
    return <div className="sidebar-project-group" key={project.id}>
      <div className={`sidebar-project-row${routeProjectId === project.id ? " is-active" : ""}`}>
        {projectSelectionMode ? <label className="sidebar-project-select">
          <input type="checkbox" checked={selectedProjectIds.includes(project.id)} disabled={!project.permissions.manage_lifecycle && !project.permissions.delete_project} onChange={() => toggleProjectSelection(project.id)} />
          <span>{project.name}</span>
        </label> : <>
          <button aria-label={`${expanded ? "Zwiń" : "Rozwiń"} foldery projektu ${project.name}`} aria-expanded={expanded} className="sidebar-expand-button" onClick={() => void toggleProject(project.id)} type="button">
            <span className={`sidebar-chevron${expanded ? " is-open" : ""}`} />
          </button>
          <Link href={`/app/projects/${project.id}`} onClick={() => setMobileOpen(false)}>
            <span className="sidebar-project-glyph" aria-hidden="true">⌘</span><span>{project.name}</span>
          </Link>
        </>}
      </div>
      {expanded && !projectSelectionMode && <div className="sidebar-folder-list">
        {loadingFolders[project.id] && <span className="sidebar-loading">Ładowanie folderów…</span>}
        {!loadingFolders[project.id] && <SidebarFolders folders={folders} projectId={project.id} pathname={pathname} onSelect={() => setMobileOpen(false)} expandedFolders={expandedFolders} onToggleFolder={(folderId) => setExpandedFolders((current) => ({ ...current, [folderId]: !(current[folderId] ?? false) }))} />}
        {!loadingFolders[project.id] && folders.length === 0 && <span className="sidebar-loading">Brak folderów</span>}
      </div>}
    </div>;
  }

  const selectedProjects = projects.filter((project) => selectedProjectIds.includes(project.id));

  async function signOut() {
    setError("");
    try {
      await apiRequest("/api/v1/auth/logout/", { method: "POST" });
      try {
        window.sessionStorage.removeItem(PROJECT_TREE_STATE_SESSION_KEY);
      } catch {
        // Signing out must continue when session storage is unavailable.
      }
      router.replace("/login");
      router.refresh();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  return (
    <>
      {!mobileOpen && <button
        aria-expanded={mobileOpen}
        aria-label="Otwórz menu"
        className="mobile-sidebar-toggle"
        onClick={() => setMobileOpen(true)}
        type="button"
      >
        <span /><span /><span />
      </button>}
      {mobileOpen && <button aria-label="Zamknij menu" className="sidebar-backdrop" onClick={() => setMobileOpen(false)} type="button" />}
      <aside className={`app-sidebar${mobileOpen ? " is-mobile-open" : ""}`} aria-label="Główna nawigacja">
        <button aria-label="Zamknij menu" className="mobile-sidebar-close" onClick={() => setMobileOpen(false)} type="button">×</button>
        <Link className="sidebar-brand" href="/app" onClick={() => setMobileOpen(false)}>
          <BrandMark />
          <span><strong>MachineCore</strong><small>ENGINEERING WORKSPACE</small></span>
        </Link>

        <div className="sidebar-company" ref={companyMenuRef}>
          <button
            aria-expanded={companyMenuOpen}
            aria-haspopup="listbox"
            aria-label={activeOrganization ? `Aktywna firma: ${activeOrganization.name}. Zmień firmę` : "Wybierz firmę"}
            className="sidebar-company-toggle"
            disabled={switchingOrganization || organizations.length === 0}
            onClick={() => setCompanyMenuOpen((value) => !value)}
            type="button"
          >
            <OrganizationMark className="sidebar-company-mark" logoUrl={activeOrganization?.logo_url} name={activeOrganization?.name ?? "Firma"} />
            <span className="sidebar-company-label">
              <strong>{switchingOrganization ? "Zmieniam firmę…" : activeOrganization?.name ?? "Wybierz firmę"}</strong>
              {activeOrganization && <small>{roleLabel(activeOrganization.role)}</small>}
            </span>
            {organizations.length > 0 && <span className={`sidebar-chevron${companyMenuOpen ? " is-open" : ""}`} />}
          </button>
          {companyMenuOpen && organizations.length > 0 && <div aria-label="Wybierz firmę" className="sidebar-company-menu" role="listbox">
            {organizations.map((organization) => <button
              aria-selected={organization.id === activeOrganizationId}
              className={`sidebar-company-option${organization.id === activeOrganizationId ? " is-active" : ""}`}
              disabled={switchingOrganization || !organization.is_active}
              key={organization.id}
              onClick={() => void switchOrganization(organization.id)}
              role="option"
              type="button"
            >
              <OrganizationMark className="sidebar-company-option-mark" logoUrl={organization.logo_url} name={organization.name} />
              <span><strong>{organization.name}</strong><small>{roleLabel(organization.role)}</small></span>
              {organization.id === activeOrganizationId && <span aria-hidden="true" className="sidebar-company-check">✓</span>}
            </button>)}
          </div>}
        </div>

        <div className="sidebar-project-heading">
          <span>PROJEKTY</span>
          <div className="sidebar-project-tools">
            {canCreateProject && <button aria-label="Utwórz nowy projekt" className="sidebar-icon-button" onClick={() => setProjectModalOpen(true)} title="Nowy projekt" type="button">+</button>}
            {canCreateProject && <button aria-label={projectSelectionMode ? "Zakończ wybieranie projektów" : "Wybierz projekty do zarządzania"} aria-pressed={projectSelectionMode} className="sidebar-icon-button" onClick={() => { setProjectSelectionMode(!projectSelectionMode); setSelectedProjectIds([]); }} title="Wybierz projekty" type="button">−</button>}
          </div>
        </div>
        {projectSelectionMode && <div className="sidebar-selection-actions">
          <p>Wybrano {selectedProjects.length} projektów</p>
          {selectedProjects.some((project) => !project.is_archived) && selectedProjects.every((project) => project.permissions.manage_lifecycle) && <button disabled={changingProjects} onClick={() => void changeSelectedProjects("archive")} type="button">Archiwizuj</button>}
          {selectedProjects.some((project) => project.is_archived) && selectedProjects.every((project) => project.permissions.manage_lifecycle) && <button disabled={changingProjects} onClick={() => void changeSelectedProjects("restore")} type="button">Przywróć</button>}
          {selectedProjects.length > 0 && selectedProjects.every((project) => project.permissions.delete_project) && <button className="is-danger" disabled={changingProjects} onClick={() => void changeSelectedProjects("delete")} type="button">Usuń permanentnie</button>}
        </div>}
        <nav className="sidebar-project-list" aria-label="Projekty firmy">
          {!activeOrganizationId ? <p className="sidebar-empty">Wybierz firmę, aby zobaczyć projekty.</p>
            : loadingProjects ? <p className="sidebar-empty" role="status">Ładowanie projektów…</p>
            : projects.some((project) => !project.is_archived) ? projects.filter((project) => !project.is_archived).map(renderProject)
            : <p className="sidebar-empty">Nie masz jeszcze aktywnych projektów.</p>}
          {activeOrganizationId && <div className="sidebar-archive">
            <button aria-expanded={archivedProjectsOpen} className="sidebar-archive-toggle" onClick={() => setArchivedProjectsOpen(!archivedProjectsOpen)} type="button">
              <span className={`sidebar-chevron${archivedProjectsOpen ? " is-open" : ""}`} />
              <span aria-hidden="true">▱</span> Zarchiwizowane projekty
            </button>
            {archivedProjectsOpen && <div className="sidebar-archive-list">
              {projects.some((project) => project.is_archived) ? projects.filter((project) => project.is_archived).map(renderProject) : <p className="sidebar-empty">Brak zarchiwizowanych projektów.</p>}
            </div>}
          </div>}
        </nav>

        <div className="sidebar-bottom">
          <Link className={`sidebar-utility-link${pathname.startsWith("/app/components") ? " is-active" : ""}`} href="/app/components" onClick={() => setMobileOpen(false)}>
            <span aria-hidden="true">◈</span> Katalog komponentów
          </Link>
          <details className="sidebar-menu-group">
            <summary><span><i aria-hidden="true">⚙</i> Ustawienia</span><span className="sidebar-menu-chevron" /></summary>
            <div className="sidebar-menu-items">
              <Link href="/app/settings/company" onClick={() => setMobileOpen(false)}>Firma i zespół</Link>
              {user.is_platform_admin && <Link href="/app/settings/accounts" onClick={() => setMobileOpen(false)}>Konta i uprawnienia</Link>}
            </div>
          </details>
          <details className="sidebar-menu-group">
            <summary><span><i aria-hidden="true">◎</i> Moje konto</span><span className="sidebar-menu-chevron" /></summary>
            <div className="sidebar-menu-items">
              <span className="sidebar-account-email">{user.first_name || user.email}</span>
              {!user.must_change_password && <Link className="mobile-mode-link" href="/app/mode">Zmień tryb</Link>}
              <Link href="/app/account" onClick={() => setMobileOpen(false)}>Profil i hasło</Link>
              <button onClick={() => void signOut()} type="button">Wyloguj się</button>
            </div>
          </details>
        </div>
        {error && <p className="sidebar-error" role="alert">{error}</p>}
      </aside>
      <ProjectCreateModal open={projectModalOpen} onClose={() => setProjectModalOpen(false)} />
    </>
  );
}

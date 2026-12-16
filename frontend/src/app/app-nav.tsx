"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { BrandMark } from "@/components/brand-mark";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { PROJECT_TREE_REFRESH_EVENT } from "@/lib/project-tree-events";
import { ProjectCreateModal } from "@/app/app/projects/project-create-modal";

export type AppUser = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_platform_admin: boolean;
  must_change_password: boolean;
};

type Organization = { id: string; name: string; role: string };
type Project = { id: string; name: string; is_archived: boolean; permissions: { manage_project: boolean } };
type Folder = { id: string; name: string; color: string; progress_percent: number; is_archived: boolean; parent_folder_id: string | null };

type OrganizationList = { active_organization_id: string | null; organizations: Organization[] };
const PROJECT_TREE_STATE_SESSION_KEY = "machinecore:project-tree-expansion";
type SidebarCache = {
  organizations: Organization[];
  activeOrganizationId: string | null;
  projects: Project[];
  foldersByProject: Record<string, Folder[]>;
};
let sidebarCache: SidebarCache = {
  organizations: [],
  activeOrganizationId: null,
  projects: [],
  foldersByProject: {},
};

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
  if (role === "owner") return "Właściciel";
  if (role === "admin") return "Administrator";
  if (role === "project_manager") return "Kierownik projektu";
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
  const [organizations, setOrganizations] = useState<Organization[]>(() => sidebarCache.organizations);
  const [activeOrganizationId, setActiveOrganizationId] = useState<string | null>(() => sidebarCache.activeOrganizationId);
  const [projects, setProjects] = useState<Project[]>(() => sidebarCache.projects);
  const [projectFolders, setProjectFolders] = useState<Record<string, Folder[]>>(() => sidebarCache.foldersByProject);
  const [expandedProjects, setExpandedProjects] = useState<Record<string, boolean>>({});
  const [expandedFolders, setExpandedFolders] = useState<Record<string, boolean>>({});
  const [expandedFoldersOrganizationId, setExpandedFoldersOrganizationId] = useState<string | null>(null);
  const [companyExpanded, setCompanyExpanded] = useState(true);
  const [loadingFolders, setLoadingFolders] = useState<Record<string, boolean>>({});
  const [showArchivedProjects, setShowArchivedProjects] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [projectModalOpen, setProjectModalOpen] = useState(false);
  const [error, setError] = useState("");
  const projectFoldersRef = useRef<Record<string, Folder[]>>(sidebarCache.foldersByProject);
  const folderRequestVersions = useRef<Record<string, number>>({});
  const activeOrganization = organizations.find((organization) => organization.id === activeOrganizationId);
  const canCreateProject = ["owner", "admin", "project_manager"].includes(activeOrganization?.role ?? "");

  const loadProjects = useCallback(async (includeArchived = showArchivedProjects) => {
    if (!activeOrganizationId) {
      setProjects([]);
      return;
    }
    try {
      const result = await apiRequest<{ projects: Project[] }>(
        `/api/v1/projects/${includeArchived ? "?include_archived=true" : ""}`,
      );
      setProjects(result.projects);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [activeOrganizationId, showArchivedProjects]);

  useEffect(() => {
    if (user.must_change_password && pathname !== "/app/account") {
      router.replace("/app/account");
    }
  }, [pathname, router, user.must_change_password]);

  useEffect(() => {
    if (user.must_change_password) return;
    let active = true;
    const timer = window.setTimeout(() => {
      void apiRequest<OrganizationList>("/api/v1/organizations/")
        .then(async (result) => {
          if (!active) return;
          setOrganizations(result.organizations);
          setActiveOrganizationId(result.active_organization_id);
          sidebarCache = { ...sidebarCache, organizations: result.organizations, activeOrganizationId: result.active_organization_id };
          setExpandedFoldersOrganizationId(result.active_organization_id);
          setExpandedFolders(
            result.active_organization_id ? readSessionExpandedFolders(result.active_organization_id) : {},
          );
          if (!result.active_organization_id) {
            setProjects([]);
            return;
          }
          const projectResult = await apiRequest<{ projects: Project[] }>("/api/v1/projects/");
          if (active) {
            setProjects(projectResult.projects);
            sidebarCache = { ...sidebarCache, projects: projectResult.projects };
          }
        })
        .catch((requestError) => {
          if (active) setError(apiErrorMessage(requestError));
        });
    }, 0);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [user.must_change_password]);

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
        sidebarCache = { ...sidebarCache, foldersByProject: { ...sidebarCache.foldersByProject, [projectId]: result.folders } };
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
    if (!organizationId || organizationId === activeOrganizationId) return;
    setError("");
    try {
      await apiRequest("/api/v1/organizations/switch/", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
      setActiveOrganizationId(organizationId);
      sidebarCache = { ...sidebarCache, activeOrganizationId: organizationId, projects: [], foldersByProject: {} };
      setProjects([]);
      setExpandedFoldersOrganizationId(organizationId);
      projectFoldersRef.current = {};
      folderRequestVersions.current = {};
      setProjectFolders({});
      setLoadingFolders({});
      setExpandedProjects({});
      setExpandedFolders({});
      try {
        window.sessionStorage.removeItem(PROJECT_TREE_STATE_SESSION_KEY);
      } catch {
        // The in-memory tree still resets when session storage is unavailable.
      }
      setMobileOpen(false);
      router.push("/app/projects");
      router.refresh();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  async function toggleProject(projectId: string) {
    const expand = !expandedProjects[projectId];
    setExpandedProjects((current) => ({ ...current, [projectId]: expand }));
    if (expand) await loadFolders(projectId);
  }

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
      <button
        aria-expanded={mobileOpen}
        aria-label={mobileOpen ? "Zamknij menu" : "Otwórz menu"}
        className="mobile-sidebar-toggle"
        onClick={() => setMobileOpen((current) => !current)}
        type="button"
      >
        <span /><span /><span />
      </button>
      {mobileOpen && <button aria-label="Zamknij menu" className="sidebar-backdrop" onClick={() => setMobileOpen(false)} type="button" />}
      <aside className={`app-sidebar${mobileOpen ? " is-mobile-open" : ""}`} aria-label="Główna nawigacja">
        <Link className="sidebar-brand" href="/app" onClick={() => setMobileOpen(false)}>
          <BrandMark />
          <span><strong>MachineCore</strong><small>ENGINEERING WORKSPACE</small></span>
        </Link>

        <div className="sidebar-company">
          <button aria-expanded={companyExpanded} className="sidebar-company-toggle" onClick={() => setCompanyExpanded((value) => !value)} type="button">
            <span className="sidebar-company-icon" aria-hidden="true">⌂</span>
            <span>{activeOrganization?.name ?? "Wybierz firmę"}</span>
            <span className={`sidebar-chevron${companyExpanded ? " is-open" : ""}`} />
          </button>
          {companyExpanded && <div className="sidebar-company-details">
            {organizations.length > 1 && <select
              aria-label="Zmień aktywną firmę"
              id="active-company"
              onChange={(event) => void switchOrganization(event.target.value)}
              value={activeOrganizationId ?? ""}
            >
              {organizations.map((organization) => <option key={organization.id} value={organization.id}>{organization.name}</option>)}
            </select>}
            {activeOrganization && <small className="sidebar-company-role">{roleLabel(activeOrganization.role)}</small>}
          </div>}
        </div>

        {companyExpanded && <><div className="sidebar-project-heading">
          <span>PROJEKTY</span>
          {canCreateProject && <button aria-label="Utwórz nowy projekt" className="sidebar-icon-button" onClick={() => setProjectModalOpen(true)} title="Nowy projekt" type="button">+</button>}
        </div>
        <nav className="sidebar-project-list" aria-label="Projekty firmy">
          {!activeOrganizationId ? (
            <p className="sidebar-empty">Wybierz firmę, aby zobaczyć projekty.</p>
          ) : projects.length ? projects.map((project) => {
            const expanded = !!expandedProjects[project.id];
            const folders = (projectFolders[project.id] ?? []).filter((folder) => !folder.is_archived);
            return (
              <div className="sidebar-project-group" key={project.id}>
                <div className={`sidebar-project-row${routeProjectId === project.id ? " is-active" : ""}`}>
                  <button
                    aria-label={`${expanded ? "Zwiń" : "Rozwiń"} foldery projektu ${project.name}`}
                    aria-expanded={expanded}
                    className="sidebar-expand-button"
                    onClick={() => void toggleProject(project.id)}
                    type="button"
                  >
                    <span className={`sidebar-chevron${expanded ? " is-open" : ""}`} />
                  </button>
                  <Link href={`/app/projects/${project.id}`} onClick={() => setMobileOpen(false)}>
                    <span className="sidebar-project-glyph" aria-hidden="true">⌘</span>
                    <span>{project.name}</span>
                  </Link>
                </div>
                {expanded && (
                  <div className="sidebar-folder-list">
                    {loadingFolders[project.id] && <span className="sidebar-loading">Ładowanie folderów…</span>}
                    {!loadingFolders[project.id] && <SidebarFolders folders={folders} projectId={project.id} pathname={pathname} onSelect={() => setMobileOpen(false)} expandedFolders={expandedFolders} onToggleFolder={(folderId) => setExpandedFolders((current) => ({ ...current, [folderId]: !(current[folderId] ?? false) }))} />}
                    {!loadingFolders[project.id] && folders.length === 0 && <span className="sidebar-loading">Brak folderów</span>}
                  </div>
                )}
              </div>
            );
          }) : <p className="sidebar-empty">Nie masz jeszcze projektów.</p>}
          {activeOrganizationId && (
            <label className="sidebar-archived-toggle">
              <input checked={showArchivedProjects} onChange={(event) => { setShowArchivedProjects(event.target.checked); void loadProjects(event.target.checked); }} type="checkbox" />
              Pokaż zarchiwizowane
            </label>
          )}
        </nav></>}

        <div className="sidebar-bottom">
          <Link className={`sidebar-utility-link${pathname.startsWith("/app/components") ? " is-active" : ""}`} href="/app/components" onClick={() => setMobileOpen(false)}>
            <span aria-hidden="true">◈</span> Katalog komponentów
          </Link>
          <details className="sidebar-menu-group">
            <summary><span><i aria-hidden="true">⚙</i> Ustawienia</span><span className="sidebar-menu-chevron" /></summary>
            <div className="sidebar-menu-items">
              <Link href="/app/settings/company" onClick={() => setMobileOpen(false)}>Firma i zespół</Link>
            </div>
          </details>
          <details className="sidebar-menu-group">
            <summary><span><i aria-hidden="true">◎</i> Moje konto</span><span className="sidebar-menu-chevron" /></summary>
            <div className="sidebar-menu-items">
              <span className="sidebar-account-email">{user.first_name || user.email}</span>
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

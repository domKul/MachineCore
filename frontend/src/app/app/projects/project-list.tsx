"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import type { AppUser } from "@/app/app-nav";
import { ProjectCreateModal } from "@/app/app/projects/project-create-modal";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { ORGANIZATION_CHANGED_EVENT } from "@/lib/organization-events";
import { notifyProjectsChanged, PROJECTS_CHANGED_EVENT } from "@/lib/project-tree-events";

type Project = {
  id: string;
  name: string;
  description: string;
  is_archived: boolean;
  tasks_total: number;
  tasks_completed: number;
  progress_percent: number;
  permissions: { manage_lifecycle: boolean; delete_project: boolean };
};

type ProjectListResponse = { projects: Project[] };
export default function ProjectList() {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [companyRole, setCompanyRole] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const requestVersion = useRef(0);

  const load = useCallback(async () => {
    const version = ++requestVersion.current;
    try {
      const [me, organization, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<{ role: string }>("/api/v1/organizations/active/"),
        apiRequest<ProjectListResponse>(
          `/api/v1/projects/${showArchived ? "?include_archived=true" : ""}`,
        ),
      ]);
      if (version !== requestVersion.current) return;
      setError("");
      setUser(me.user);
      setCompanyRole(organization.role);
      setProjects(result.projects);
    } catch (requestError) {
      if (version !== requestVersion.current) return;
      setError(apiErrorMessage(requestError));
      if (apiErrorMessage(requestError).toLowerCase().includes("zaloguj")) {
        router.replace("/login");
      }
    }
  }, [router, showArchived]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    function organizationChanged() { void load(); }
    window.addEventListener(ORGANIZATION_CHANGED_EVENT, organizationChanged);
    window.addEventListener(PROJECTS_CHANGED_EVENT, organizationChanged);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener(ORGANIZATION_CHANGED_EVENT, organizationChanged);
      window.removeEventListener(PROJECTS_CHANGED_EVENT, organizationChanged);
    };
  }, [load]);

  async function setArchived(project: Project, archived: boolean) {
    if (archived && !window.confirm(`Zarchiwizować projekt „${project.name}”?`)) return;
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/${project.id}/archive/`, {
        method: "POST",
        body: JSON.stringify({ archived }),
      });
      setNotice(archived ? "Projekt został zarchiwizowany." : "Projekt został przywrócony.");
      notifyProjectsChanged();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function deleteProject(project: Project) {
    if (window.prompt(`Trwałe usunięcie projektu „${project.name}” usunie jego dane i pliki. Wpisz USUŃ, aby potwierdzić.`) !== "USUŃ") return;
    setPending(true); setError("");
    try {
      await apiRequest("/api/v1/projects/lifecycle/", {
        method: "POST", body: JSON.stringify({ project_ids: [project.id], action: "delete", confirmation: "USUŃ" }),
      });
      setNotice("Projekt został trwale usunięty.");
      notifyProjectsChanged();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  const canCreate = ["owner", "admin", "project_manager"].includes(companyRole);

  if (!user) {
    return (
      <main className="app-loading" role={error ? undefined : "status"}>
        {error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href="/app">Wróć do wyboru firmy</Link></div> : "Ładowanie projektów…"}
      </main>
    );
  }

  return (
    <div className="app-page">
      <main className="content-wrap">
        <div className="page-heading project-heading">
          <div>
            <p className="eyebrow">Przestrzeń firmy</p>
            <h1>Projekty</h1>
            <p className="intro">Otwórz mapę projektu, aby przejść do folderów i zadań.</p>
          </div>
          <div className="project-list-actions">
            <label className="checkbox-line">
              <input checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} type="checkbox" />
              Zarchiwizowane projekty
            </label>
            {canCreate && <button className="button button-primary" onClick={() => setCreateOpen(true)} type="button">+ Nowy projekt</button>}
          </div>
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}

        {projects.some((project) => project.is_archived === showArchived) ? (
          <section aria-label="Lista projektów" className="project-grid">
            {projects.filter((project) => project.is_archived === showArchived).map((project) => (
              <article className={`project-card${project.is_archived ? " is-archived" : ""}`} key={project.id}>
                <Link className="project-card-main" href={`/app/projects/${project.id}`}>
                  <span className="project-card-mark" aria-hidden="true">↗</span>
                  <span className="project-card-title">{project.name}</span>
                  <span className="project-card-description">{project.description || "Brak opisu projektu."}</span>
                  <span className="project-progress-meta">
                    <span>{project.progress_percent}%</span>
                    <span>{project.tasks_completed}/{project.tasks_total} zadań</span>
                  </span>
                  <span className="project-progress-track" aria-label={`Postęp ${project.progress_percent}%`}>
                    <span style={{ width: `${project.progress_percent}%` }} />
                  </span>
                </Link>
                {project.permissions.manage_lifecycle && (
                  <button
                    className="button button-quiet project-archive-button"
                    disabled={pending}
                    onClick={() => void setArchived(project, !project.is_archived)}
                    type="button"
                  >
                    {project.is_archived ? "Przywróć" : "Archiwizuj"}
                  </button>
                )}
                {project.permissions.delete_project && <button className="button button-danger-quiet project-archive-button" disabled={pending} onClick={() => void deleteProject(project)} type="button">Usuń permanentnie</button>}
              </article>
            ))}
          </section>
        ) : (
          <section className="empty-card">
            <h2>{showArchived ? "Brak zarchiwizowanych projektów" : "Tu jeszcze nie ma projektów"}</h2>
            <p>Utwórz projekt i dodaj własne foldery albo poproś o przypisanie do projektu.</p>
          </section>
        )}

      </main>
      <ProjectCreateModal open={createOpen} onClose={() => setCreateOpen(false)} />
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { ProjectCreateModal } from "@/app/app/projects/project-create-modal";
import { apiErrorMessage, apiRequest } from "@/lib/api";

type Project = {
  id: string;
  name: string;
  description: string;
  is_archived: boolean;
  tasks_total: number;
  tasks_completed: number;
  progress_percent: number;
  permissions: { manage_project: boolean; edit_content: boolean };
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

  const load = useCallback(async () => {
    try {
      const [me, organization, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<{ role: string }>("/api/v1/organizations/active/"),
        apiRequest<ProjectListResponse>(
          `/api/v1/projects/${showArchived ? "?include_archived=true" : ""}`,
        ),
      ]);
      setUser(me.user);
      setCompanyRole(organization.role);
      setProjects(result.projects);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
      if (apiErrorMessage(requestError).toLowerCase().includes("zaloguj")) {
        router.replace("/login");
      }
    }
  }, [router, showArchived]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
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
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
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
      <AppNav user={user} />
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
              Pokaż zarchiwizowane
            </label>
            {canCreate && <button className="button button-primary" onClick={() => setCreateOpen(true)} type="button">+ Nowy projekt</button>}
          </div>
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}

        {projects.length ? (
          <section aria-label="Lista projektów" className="project-grid">
            {projects.map((project) => (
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
                {project.permissions.manage_project && (
                  <button
                    className="button button-quiet project-archive-button"
                    disabled={pending}
                    onClick={() => void setArchived(project, !project.is_archived)}
                    type="button"
                  >
                    {project.is_archived ? "Przywróć" : "Archiwizuj"}
                  </button>
                )}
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

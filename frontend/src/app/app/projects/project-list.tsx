"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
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
type FolderDraft = { key: number; name: string; description: string };

export default function ProjectList() {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [companyRole, setCompanyRole] = useState("");
  const [projects, setProjects] = useState<Project[]>([]);
  const [showArchived, setShowArchived] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [folders, setFolders] = useState<FolderDraft[]>([]);
  const [nextFolderKey, setNextFolderKey] = useState(0);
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

  function addFolder() {
    setFolders((current) => [...current, { key: nextFolderKey, name: "", description: "" }]);
    setNextFolderKey((key) => key + 1);
  }

  function updateFolder(key: number, patch: Partial<FolderDraft>) {
    setFolders((current) => current.map((folder) => (folder.key === key ? { ...folder, ...patch } : folder)));
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    try {
      const result = await apiRequest<{ project: { id: string } }>("/api/v1/projects/", {
        method: "POST",
        body: JSON.stringify({
          name,
          description,
          folders: folders.map(({ name: folderName, description: folderDescription }) => ({
            name: folderName,
            description: folderDescription,
          })),
        }),
      });
      router.push(`/app/projects/${result.project.id}`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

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
          <label className="checkbox-line">
            <input checked={showArchived} onChange={(event) => setShowArchived(event.target.checked)} type="checkbox" />
            Pokaż zarchiwizowane
          </label>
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

        {canCreate && (
          <section className="panel project-create-panel">
            <div className="panel-heading">
              <div>
                <p className="eyebrow">Nowy obszar pracy</p>
                <h2>Utwórz projekt</h2>
              </div>
            </div>
            <form className="form-stack" onSubmit={createProject}>
              <label htmlFor="project-name">Nazwa projektu</label>
              <input id="project-name" maxLength={200} onChange={(event) => setName(event.target.value)} required value={name} />
              <label htmlFor="project-description">Opis</label>
              <textarea id="project-description" maxLength={8000} onChange={(event) => setDescription(event.target.value)} rows={3} value={description} />
              <div className="folder-draft-heading">
                <div>
                  <h3>Foldery początkowe</h3>
                  <p>Dodaj dowolną liczbę folderów z własnymi nazwami.</p>
                </div>
                <button className="button button-secondary" onClick={addFolder} type="button">+ Dodaj folder</button>
              </div>
              {folders.map((folder, index) => (
                <fieldset className="folder-draft" key={folder.key}>
                  <legend>Folder {index + 1}</legend>
                  <label htmlFor={`folder-${folder.key}-name`}>Nazwa</label>
                  <input
                    id={`folder-${folder.key}-name`}
                    maxLength={200}
                    onChange={(event) => updateFolder(folder.key, { name: event.target.value })}
                    required
                    value={folder.name}
                  />
                  <label htmlFor={`folder-${folder.key}-description`}>Opis</label>
                  <textarea
                    id={`folder-${folder.key}-description`}
                    maxLength={4000}
                    onChange={(event) => updateFolder(folder.key, { description: event.target.value })}
                    rows={2}
                    value={folder.description}
                  />
                  <button
                    className="subtle-link"
                    onClick={() => setFolders((current) => current.filter((value) => value.key !== folder.key))}
                    type="button"
                  >
                    Usuń folder początkowy
                  </button>
                </fieldset>
              ))}
              <button className="button button-primary" disabled={pending} type="submit">
                {pending ? "Tworzenie…" : "Utwórz projekt"}
              </button>
            </form>
          </section>
        )}
      </main>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { notifyProjectTreeChanged } from "@/lib/project-tree-events";
import { FOLDER_COLORS, FolderColorPicker } from "@/components/folder-color-picker";

type FolderDetails = {
  id: string;
  name: string;
  description: string;
  color: string;
  is_archived: boolean;
};

export default function FolderEditor({ projectId, folderId }: { projectId: string; folderId?: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [projectName, setProjectName] = useState("");
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [color, setColor] = useState(FOLDER_COLORS[0].value);
  const [isArchived, setIsArchived] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, project] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<{ project: { name: string }; permissions: { manage_project: boolean } }>(`/api/v1/projects/${projectId}/`),
      ]);
      if (!project.permissions.manage_project) {
        router.replace(`/app/projects/${projectId}`);
        return;
      }
      setUser(me.user);
      setProjectName(project.project.name);
      if (folderId) {
        const folder = await apiRequest<{ folder: FolderDetails }>(`/api/v1/projects/folders/${folderId}/`);
        setName(folder.folder.name);
        setDescription(folder.folder.description);
        setColor(folder.folder.color);
        setIsArchived(folder.folder.is_archived);
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [folderId, projectId, router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    try {
      const path = folderId
        ? `/api/v1/projects/folders/${folderId}/`
        : `/api/v1/projects/${projectId}/folders/`;
      await apiRequest(path, {
        method: folderId ? "PATCH" : "POST",
        body: JSON.stringify({ name, description, color }),
      });
      notifyProjectTreeChanged(projectId);
      router.push(`/app/projects/${projectId}`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function archive(archived: boolean) {
    if (archived && !window.confirm(`Zarchiwizować folder „${name}”?`)) return;
    setPending(true);
    setError("");
    try {
      await apiRequest(`/api/v1/projects/folders/${folderId}/archive/`, {
        method: "POST",
        body: JSON.stringify({ archived }),
      });
      notifyProjectTreeChanged(projectId);
      router.push(`/app/projects/${projectId}`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user) return <main className="app-loading" role={error ? undefined : "status"}>{error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href={`/app/projects/${projectId}`}>Wróć do mapy projektu</Link></div> : "Ładowanie folderu…"}</main>;

  return (
    <div className="app-page">
      <AppNav user={user} />
      <main className="content-wrap narrow-content">
        <nav aria-label="Okruszki nawigacyjne" className="breadcrumbs">
          <Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span>
          <Link href={`/app/projects/${projectId}`}>{projectName || "Projekt"}</Link><span aria-hidden="true">/</span>
          <span>{folderId ? "Edytuj folder" : "Nowy folder"}</span>
        </nav>
        <section className="panel project-create-panel">
          <p className="eyebrow">Folder projektu</p>
          <h1>{folderId ? "Edytuj folder" : "Dodaj folder"}</h1>
          <form className="form-stack" onSubmit={save}>
            <label htmlFor="folder-name">Nazwa folderu</label>
            <input id="folder-name" maxLength={200} onChange={(event) => setName(event.target.value)} required value={name} />
            <label htmlFor="folder-description">Opis</label>
            <textarea id="folder-description" maxLength={4000} onChange={(event) => setDescription(event.target.value)} rows={4} value={description} />
            <FolderColorPicker onChange={setColor} value={color} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <div className="form-actions">
              <Link className="button button-quiet" href={`/app/projects/${projectId}`}>Anuluj</Link>
              <button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz folder"}</button>
            </div>
          </form>
          {folderId && (
            <div className="archive-action-row">
              <p>{isArchived ? "Folder jest zarchiwizowany." : "Archiwizacja usuwa folder z aktywnej mapy."}</p>
              <button className="button button-quiet" disabled={pending} onClick={() => void archive(!isArchived)} type="button">
                {isArchived ? "Przywróć folder" : "Archiwizuj folder"}
              </button>
            </div>
          )}
        </section>
      </main>
    </div>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import type { AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { notifyProjectsChanged } from "@/lib/project-tree-events";

type ProjectDetails = {
  project: { id: string; name: string; description: string };
  permissions: { manage_project: boolean };
};

export default function ProjectEditor({ projectId }: { projectId: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<ProjectDetails>(`/api/v1/projects/${projectId}/`),
      ]);
      if (!result.permissions.manage_project) {
        router.replace(`/app/projects/${projectId}`);
        return;
      }
      setUser(me.user);
      setName(result.project.name);
      setDescription(result.project.description);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [projectId, router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      await apiRequest(`/api/v1/projects/${projectId}/`, {
        method: "PATCH",
        body: JSON.stringify({ name, description }),
      });
      notifyProjectsChanged();
      router.push(`/app/projects/${projectId}`);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user) return <main className="app-loading" role={error ? undefined : "status"}>{error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href={`/app/projects/${projectId}`}>Wróć do projektu</Link></div> : "Ładowanie projektu…"}</main>;

  return (
    <div className="app-page">
      <main className="content-wrap narrow-content">
        <nav aria-label="Okruszki nawigacyjne" className="breadcrumbs">
          <Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span>
          <Link href={`/app/projects/${projectId}`}>{name}</Link><span aria-hidden="true">/</span><span>Edytuj</span>
        </nav>
        <section className="panel project-create-panel">
          <p className="eyebrow">Ustawienia projektu</p>
          <h1>Edytuj projekt</h1>
          <form className="form-stack" onSubmit={save}>
            <label htmlFor="project-name">Nazwa projektu</label>
            <input id="project-name" maxLength={200} onChange={(event) => setName(event.target.value)} required value={name} />
            <label htmlFor="project-description">Opis</label>
            <textarea id="project-description" maxLength={8000} onChange={(event) => setDescription(event.target.value)} rows={5} value={description} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <div className="form-actions">
              <Link className="button button-quiet" href={`/app/projects/${projectId}`}>Anuluj</Link>
              <button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz zmiany"}</button>
            </div>
          </form>
        </section>
      </main>
    </div>
  );
}

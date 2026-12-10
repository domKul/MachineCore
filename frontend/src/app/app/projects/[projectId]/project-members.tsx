"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest } from "@/lib/api";

type ProjectMember = { id: string; user_id: number; email: string; name: string; organization_role: string | null };
type Candidate = { user_id: number; email: string; name: string; role: string };
type MemberResponse = { members: ProjectMember[]; candidates: Candidate[] };
type ProjectResponse = { project: { name: string }; permissions: { manage_members: boolean } };

const roleLabels: Record<string, string> = {
  project_manager: "Kierownik projektu",
  editor: "Edytor",
};

export default function ProjectMembers({ projectId }: { projectId: string }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [projectName, setProjectName] = useState("");
  const [members, setMembers] = useState<ProjectMember[]>([]);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selectedUser, setSelectedUser] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, project, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<ProjectResponse>(`/api/v1/projects/${projectId}/`),
        apiRequest<MemberResponse>(`/api/v1/projects/${projectId}/members/`),
      ]);
      if (!project.permissions.manage_members) {
        router.replace(`/app/projects/${projectId}`);
        return;
      }
      setUser(me.user);
      setProjectName(project.project.name);
      setMembers(result.members);
      setCandidates(result.candidates);
      setSelectedUser((current) => current || String(result.candidates[0]?.user_id ?? ""));
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [projectId, router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function assign(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedUser) return;
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/${projectId}/members/`, {
        method: "POST",
        body: JSON.stringify({ user_id: Number(selectedUser) }),
      });
      setNotice("Członek został przypisany do projektu.");
      setSelectedUser("");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function remove(member: ProjectMember) {
    if (!window.confirm(`Usunąć przypisanie ${member.email} do projektu?`)) return;
    setError("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/projects/${projectId}/members/${member.id}/`, { method: "DELETE" });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user) return <main className="app-loading" role={error ? undefined : "status"}>{error ? <div className="load-error-state"><p role="alert">{error}</p><Link className="button button-secondary" href={`/app/projects/${projectId}`}>Wróć do projektu</Link></div> : "Ładowanie dostępu do projektu…"}</main>;

  return (
    <div className="app-page">
      <AppNav user={user} />
      <main className="content-wrap narrow-content">
        <nav aria-label="Okruszki nawigacyjne" className="breadcrumbs">
          <Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span>
          <Link href={`/app/projects/${projectId}`}>{projectName || "Projekt"}</Link><span aria-hidden="true">/</span><span>Dostęp</span>
        </nav>
        <div className="page-heading"><div><p className="eyebrow">Uprawnienia</p><h1>Dostęp do projektu</h1><p className="intro">Przypisz kierowników i edytorów należących do tej firmy.</p></div></div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        <section className="panel project-create-panel">
          <h2>Przypisz członka</h2>
          {candidates.length ? (
            <form className="inline-form" onSubmit={assign}>
              <label className="visually-hidden" htmlFor="project-member">Członek firmy</label>
              <select id="project-member" onChange={(event) => setSelectedUser(event.target.value)} required value={selectedUser}>
                {candidates.map((candidate) => (
                  <option key={candidate.user_id} value={candidate.user_id}>
                    {candidate.name} · {roleLabels[candidate.role] ?? candidate.role}
                  </option>
                ))}
              </select>
              <button className="button button-primary" disabled={pending} type="submit">Przypisz</button>
            </form>
          ) : <p className="empty-message">Brak wolnych kierowników lub edytorów do przypisania.</p>}
        </section>
        <section className="panel member-panel">
          <div className="section-heading"><h2>Przypisani członkowie</h2><span>{members.length}</span></div>
          {members.length ? (
            <ul className="member-list">
              {members.map((member) => (
                <li className="member-row" key={member.id}>
                  <div className="member-avatar" aria-hidden="true">{member.name.slice(0, 1).toUpperCase()}</div>
                  <div className="member-identity"><strong>{member.name}</strong><span>{member.email}</span></div>
                  <span className="role-badge">{roleLabels[member.organization_role ?? ""] ?? "Brak roli"}</span>
                  <button className="button button-quiet" disabled={pending} onClick={() => void remove(member)} type="button">Usuń przypisanie</button>
                </li>
              ))}
            </ul>
          ) : <p className="empty-message">Do projektu nie przypisano jeszcze kierowników ani edytorów.</p>}
        </section>
        <Link className="subtle-link" href={`/app/projects/${projectId}`}>Wróć do mapy projektu</Link>
      </main>
    </div>
  );
}

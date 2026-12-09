"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiRequest, ApiError } from "@/lib/api";

type Organization = {
  id: string;
  name: string;
  slug: string;
  role: string;
  is_current: boolean;
  default_currency: string;
};
type Session = {
  user: { email: string; first_name: string; last_name: string; is_staff: boolean };
  organizations: Organization[];
  active_organization_id: string | null;
};
type Member = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  role: string;
  is_active: boolean;
};
type Invitation = { id: string; email: string; role: string; expires_at: string; accepted_at: string | null };
type Project = { id: string; code: string; name: string; status: string; due_date: string | null; budget: string | null; budget_currency: string };

const roleLabels: Record<string, string> = {
  owner: "Właściciel",
  admin: "Administrator",
  project_manager: "Kierownik projektu",
  engineer: "Konstruktor",
  electrical_engineer: "Elektryk",
  automation_engineer: "Automatyk",
  procurement: "Zakupy",
  viewer: "Podgląd",
};
const roleOptions = Object.entries(roleLabels).filter(([role]) => !["owner", "admin"].includes(role));

export default function Home() {
  const router = useRouter();
  const [session, setSession] = useState<Session | null>(null);
  const [members, setMembers] = useState<Member[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [orgName, setOrgName] = useState("");
  const [orgSlug, setOrgSlug] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("engineer");
  const [projectCode, setProjectCode] = useState("");
  const [projectName, setProjectName] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [settingsOpen, setSettingsOpen] = useState(false);

  const loadSession = useCallback(async () => {
    setLoading(true);
    try {
      const current = await apiRequest<Session>("/api/v1/auth/session/");
      setSession(current);
      setError("");
      const active = current.organizations.find((organization) => organization.is_current);
      if (active) {
        setProjects(await apiRequest<Project[]>(`/api/v1/organizations/${active.id}/projects/`));
      } else {
        setProjects([]);
      }
      if (active && ["owner", "admin"].includes(active.role)) {
        const [memberRows, inviteRows] = await Promise.all([
          apiRequest<Member[]>(`/api/v1/organizations/${active.id}/members/`),
          apiRequest<Invitation[]>(`/api/v1/organizations/${active.id}/invitations/`),
        ]);
        setMembers(memberRows);
        setInvitations(inviteRows.filter((invite) => !invite.accepted_at));
      } else {
        setMembers([]);
        setInvitations([]);
      }
    } catch (caught) {
      if (caught instanceof ApiError && [401, 403].includes(caught.status)) {
        router.replace("/login");
        return;
      }
      setError(caught instanceof Error ? caught.message : "Nie udało się pobrać danych.");
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    void Promise.resolve().then(loadSession);
  }, [loadSession]);

  async function switchOrganization(organizationId: string) {
    setError("");
    try {
      await apiRequest(`/api/v1/organizations/${organizationId}/switch/`, { method: "POST", body: "{}" });
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zmienić organizacji.");
    }
  }

  async function signOut() {
    try {
      await apiRequest("/api/v1/auth/logout/", { method: "POST", body: "{}" });
      router.replace("/login");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się wylogować.");
    }
  }

  async function createOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      const created = await apiRequest<Organization>("/api/v1/organizations/", {
        method: "POST",
        body: JSON.stringify({ name: orgName, slug: orgSlug }),
      });
      setNotice(`Utworzono organizację ${created.name}.`);
      setOrgName("");
      setOrgSlug("");
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się utworzyć organizacji.");
    }
  }

  async function createProject(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const active = session?.organizations.find((organization) => organization.is_current);
    if (!active) return;
    setError("");
    try {
      const created = await apiRequest<Project>(`/api/v1/organizations/${active.id}/projects/`, {
        method: "POST",
        body: JSON.stringify({ code: projectCode, name: projectName }),
      });
      setProjectCode("");
      setProjectName("");
      setNotice(`Utworzono projekt ${created.code}.`);
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się utworzyć projektu.");
    }
  }

  async function inviteMember(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const active = session?.organizations.find((organization) => organization.is_current);
    if (!active) return;
    setError("");
    try {
      await apiRequest(`/api/v1/organizations/${active.id}/invitations/`, {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setInviteEmail("");
      setNotice("Wysłano zaproszenie.");
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się wysłać zaproszenia.");
    }
  }

  async function updateMember(member: Member, role?: string, isActive?: boolean) {
    const active = session?.organizations.find((organization) => organization.is_current);
    if (!active) return;
    try {
      await apiRequest(`/api/v1/organizations/${active.id}/members/${member.id}/`, {
        method: "PATCH",
        body: JSON.stringify({
          ...(role ? { role } : {}),
          ...(isActive === undefined ? {} : { is_active: isActive }),
        }),
      });
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zmienić członkostwa.");
    }
  }

  async function revokeInvitation(invitation: Invitation) {
    const active = session?.organizations.find((organization) => organization.is_current);
    if (!active) return;
    try {
      await apiRequest(
        `/api/v1/organizations/${active.id}/invitations/${invitation.id}/revoke/`,
        { method: "POST", body: "{}" },
      );
      await loadSession();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się unieważnić zaproszenia.");
    }
  }

  if (loading && !session) {
    return <main className="app-shell"><div className="loading-card">Ładowanie konta…</div></main>;
  }
  if (!session) return <main className="app-shell"><div className="loading-card">{error || "Ładowanie…"}</div></main>;

  const activeOrganization = session.organizations.find((organization) => organization.is_current);
  const canManage = Boolean(activeOrganization && ["owner", "admin"].includes(activeOrganization.role));
  const canCreateProject = Boolean(activeOrganization && ["owner", "admin", "project_manager"].includes(activeOrganization.role));

  return (
    <main className="app-shell">
      <header className="topbar">
        <button className="sidebar-toggle" type="button" aria-label={sidebarOpen ? "Zamknij menu" : "Otwórz menu"} aria-expanded={sidebarOpen} onClick={() => setSidebarOpen((open) => !open)}>☰</button>
        <Link className="brand" href="/" aria-label="MachineCore — strona główna">
          <span className="brand-mark" aria-hidden="true">M</span><span>MachineCore</span>
        </Link>
        <div className="account-bar">
          <span>{session.user.first_name || session.user.email}</span>
          <button className="button button-quiet" onClick={signOut}>Wyloguj</button>
        </div>
      </header>

      <div className="app-layout">
      <aside className={`sidebar ${sidebarOpen ? "sidebar-open" : ""}`} aria-label="Nawigacja przestrzeni">
        <div className="sidebar-organization">
          <span className="organization-monogram" aria-hidden="true">{activeOrganization?.name.slice(0, 1).toUpperCase() ?? "M"}</span>
          <span><small>ORGANIZACJA</small><strong>{activeOrganization?.name ?? "Twoje konto"}</strong></span>
          <span className="sidebar-chevron" aria-hidden="true">⌄</span>
        </div>
        <a className="sidebar-link sidebar-link-active" href="#organizations" onClick={() => setSidebarOpen(false)}><span aria-hidden="true">▦</span> Organizacje</a>
        <div className="sidebar-section-heading"><span>PROJEKTY</span></div>
        <Link className="sidebar-link" href="/catalog" onClick={() => setSidebarOpen(false)}><span aria-hidden="true">▤</span> Katalog komponentów</Link>
        <nav className="project-tree-list" id="projects" aria-label="Projekty organizacji">
          {projects.length === 0 ? <p className="project-tree-empty">Brak aktywnych projektów</p> : projects.map((project) => (
            <Link className="project-tree-link" href={`/projects/${project.id}`} key={project.id} onClick={() => setSidebarOpen(false)}>
              <span aria-hidden="true">⌁</span><span>{project.code}</span>
            </Link>
          ))}
        </nav>
        <div className="sidebar-bottom">
          <a className="sidebar-link" href="#settings" onClick={() => { setSettingsOpen(true); setSidebarOpen(false); }}><span aria-hidden="true">⚙</span> Ustawienia i dostęp</a>
          <div className="sidebar-user"><span className="avatar">{(session.user.first_name || session.user.email).slice(0, 1).toUpperCase()}</span><span><strong>{session.user.first_name || "Twoje konto"}</strong><small>{activeOrganization ? roleLabels[activeOrganization.role] ?? activeOrganization.role : session.user.email}</small></span></div>
        </div>
      </aside>
      <section className="workspace">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Przestrzeń robocza</p>
            <h1>Organizacje</h1>
            <p className="intro">Wybierz organizację, aby przejść do jej pracy i projektów.</p>
          </div>
          <span className="locale-chip">pl-PL · Europe/Warsaw · PLN</span>
        </div>

        {error && <p className="notice notice-error" role="alert">{error}</p>}
        {notice && <p className="notice notice-success" role="status">{notice}</p>}

        <section id="organizations" aria-label="Organizacje">
        <div className="section-title"><div><h2>Twoje organizacje</h2><p>Przełącz aktywną przestrzeń roboczą</p></div><span className="count-chip">{session.organizations.length} {session.organizations.length === 1 ? "organizacja" : "organizacje"}</span></div>
        <div className="org-grid">
          {session.organizations.map((organization) => (
            <button
              className={`org-card ${organization.is_current ? "org-card-active" : ""}`}
              key={organization.id}
              onClick={() => void switchOrganization(organization.id)}
              aria-pressed={organization.is_current}
            >
              <span className="org-icon" aria-hidden="true">{organization.name.slice(0, 1).toUpperCase()}</span>
              <span className="org-card-body">
                <strong>{organization.name}</strong>
                <span>{roleLabels[organization.role] ?? organization.role}</span>
              </span>
              {organization.is_current && <span className="active-label">Aktywna</span>}
            </button>
          ))}
          {session.organizations.length === 0 && !session.user.is_staff && (
            <div className="empty-card">
              <strong>Brak aktywnych organizacji</strong>
              <p>Poproś administratora o zaproszenie do organizacji.</p>
            </div>
          )}
        </div>
        </section>

        <section id="projects-list" aria-label="Projekty">
          <div className="section-title"><div><h2>Projekty</h2><p>{activeOrganization ? `Projekty organizacji ${activeOrganization.name}` : "Najpierw wybierz aktywną organizację"}</p></div><span className="count-chip">{projects.length} {projects.length === 1 ? "projekt" : "projektów"}</span></div>
          {canCreateProject && <form className="project-create-form" onSubmit={createProject}>
            <label>Kod projektu<input value={projectCode} onChange={(event) => setProjectCode(event.target.value)} required maxLength={64} placeholder="np. MC-2026-01" /></label>
            <label>Nazwa projektu<input value={projectName} onChange={(event) => setProjectName(event.target.value)} required maxLength={200} placeholder="np. Linia pakująca" /></label>
            <button className="button button-primary" type="submit">Utwórz projekt</button>
          </form>}
          <div className="project-card-grid">
            {projects.map((project) => <Link className="project-card" href={`/projects/${project.id}`} key={project.id}>
              <span className="project-card-mark" aria-hidden="true">{project.code.slice(0, 1)}</span>
              <span className="project-card-copy"><strong>{project.name}</strong><small>{project.code} · {project.status === "draft" ? "Szkic" : project.status === "active" ? "W realizacji" : project.status}</small></span>
              <span className="project-card-arrow" aria-hidden="true">→</span>
            </Link>)}
            {projects.length === 0 && <div className="empty-card"><strong>Nie ma jeszcze projektów</strong><p>Utwórz projekt, aby rozpocząć budowę struktury maszyny.</p></div>}
          </div>
        </section>

        <details className="settings-disclosure" id="settings" open={settingsOpen} onToggle={(event) => setSettingsOpen(event.currentTarget.open)}>
        <summary><span className="settings-symbol" aria-hidden="true">⚙</span><span><strong>Ustawienia i dostęp</strong><small>Zarządzaj kontem, organizacją i członkami</small></span><span className="disclosure-chevron" aria-hidden="true">⌄</span></summary>
        <div className="settings-content">
        {session.user.is_staff && (
          <section className="panel" aria-labelledby="create-org-title">
            <div className="panel-heading">
              <div><p className="eyebrow">Administrator platformy</p><h2 id="create-org-title">Utwórz organizację</h2></div>
            </div>
            <form className="inline-form" onSubmit={createOrganization}>
              <label>Nazwa<input value={orgName} onChange={(event) => setOrgName(event.target.value)} required maxLength={200} /></label>
              <label>Identyfikator<input value={orgSlug} onChange={(event) => setOrgSlug(event.target.value)} placeholder="np. firma-demo" maxLength={80} /></label>
              <button className="button button-primary" type="submit">Utwórz</button>
            </form>
          </section>
        )}

        {activeOrganization && canManage && (
          <section className="panel" aria-labelledby="members-title">
            <div className="panel-heading">
              <div><p className="eyebrow">{activeOrganization.name}</p><h2 id="members-title">Użytkownicy i zaproszenia</h2></div>
              <span className="count-chip">{members.filter((member) => member.is_active).length} aktywnych</span>
            </div>
            <form className="invite-form" onSubmit={inviteMember}>
              <label>E-mail<input type="email" value={inviteEmail} onChange={(event) => setInviteEmail(event.target.value)} required /></label>
              <label>Rola<select value={inviteRole} onChange={(event) => setInviteRole(event.target.value)}>
                {roleOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select></label>
              <button className="button button-primary" type="submit">Wyślij zaproszenie</button>
            </form>
            <div className="table-wrap">
              <table>
                <thead><tr><th>Użytkownik</th><th>Rola</th><th>Status</th><th>Akcja</th></tr></thead>
                <tbody>
                  {members.map((member) => (
                    <tr key={member.id}>
                      <td><strong>{member.first_name || member.last_name ? `${member.first_name} ${member.last_name}`.trim() : member.email}</strong><small>{member.email}</small></td>
                      <td>{roleLabels[member.role] ?? member.role}</td>
                      <td><span className={`member-status ${member.is_active ? "" : "member-status-muted"}`}>{member.is_active ? "Aktywny" : "Nieaktywny"}</span></td>
                      <td>
                        {member.role !== "owner" && <div className="row-actions">
                          <select aria-label={`Rola ${member.email}`} value={member.role} onChange={(event) => void updateMember(member, event.target.value)}>
                            {roleOptions.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
                          </select>
                          <button className="text-button" onClick={() => void updateMember(member, undefined, !member.is_active)}>{member.is_active ? "Dezaktywuj" : "Aktywuj"}</button>
                        </div>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {invitations.length > 0 && <div className="pending-list">
              <h3>Oczekujące zaproszenia</h3>
              {invitations.map((invitation) => <div className="pending-row" key={invitation.id}>
                <span><strong>{invitation.email}</strong><small>{roleLabels[invitation.role]} · wygasa {new Date(invitation.expires_at).toLocaleDateString("pl-PL")}</small></span>
                <button className="text-button" onClick={() => void revokeInvitation(invitation)}>Unieważnij</button>
              </div>)}
            </div>}
          </section>
        )}
        {!canManage && !session.user.is_staff && <p className="settings-hint">Ustawieniami tej organizacji zarządza jej administrator.</p>}
        </div>
        </details>

        <section className="security-note">
          <span className="security-icon" aria-hidden="true">✓</span>
          <p>Aktywna organizacja jest weryfikowana przez serwer przy każdym żądaniu.</p>
        </section>
      </section>
      </div>
      <footer>MachineCore · bezpieczna przestrzeń pracy inżynierskiej</footer>
    </main>
  );
}

"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest, RequestError } from "@/lib/api";
import type { AppUser } from "../../../app-nav";

type Organization = {
  id: string;
  name: string;
  slug: string;
  role: string;
  locale: string;
  timezone: string;
  default_currency: string;
};

type Membership = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  email_verified: boolean;
  must_change_password: boolean;
  role: string;
  is_active: boolean;
  joined_at: string;
};

type Invitation = {
  id: string;
  email: string;
  role: string;
  status: string;
  expires_at: string;
  created_at: string;
};

type OrganizationList = { active_organization_id: string | null; organizations: Organization[] };

const roles = [
  ["editor", "Edytor projektu"],
  ["observer", "Obserwator"],
];

export default function CompanySettingsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [organizations, setOrganizations] = useState<OrganizationList | null>(null);
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [members, setMembers] = useState<Membership[]>([]);
  const [invitations, setInvitations] = useState<Invitation[]>([]);
  const [name, setName] = useState("");
  const [locale, setLocale] = useState("pl-PL");
  const [timezone, setTimezone] = useState("Europe/Warsaw");
  const [currency, setCurrency] = useState("PLN");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("editor");
  const [newUserEmail, setNewUserEmail] = useState("");
  const [newUserRole, setNewUserRole] = useState("editor");
  const [memberRoles, setMemberRoles] = useState<Record<string, string>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, organizationList] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<OrganizationList>("/api/v1/organizations/"),
      ]);
      setUser(me.user);
      setOrganizations(organizationList);
      if (!organizationList.active_organization_id) {
        setOrganization(null);
        return;
      }
      const active = await apiRequest<Organization>("/api/v1/organizations/active/");
      setOrganization(active);
      setName(active.name);
      setLocale(active.locale);
      setTimezone(active.timezone);
      setCurrency(active.default_currency);
      if (active.role === "owner") {
        const [memberData, invitationData] = await Promise.all([
          apiRequest<{ members: Membership[] }>("/api/v1/organizations/active/members/"),
          apiRequest<{ invitations: Invitation[] }>("/api/v1/organizations/active/invitations/"),
        ]);
        setMembers(memberData.members);
        setInvitations(invitationData.invitations);
        setMemberRoles(Object.fromEntries(memberData.members.map((member) => [member.id, member.role])));
      }
    } catch {
      router.replace("/login");
    }
  }, [router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function switchOrganization(organizationId: string) {
    setError("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/switch/", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function saveOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/active/", {
        method: "PATCH",
        body: JSON.stringify({ name, locale, timezone, default_currency: currency }),
      });
      setNotice("Zapisano ustawienia firmy.");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function createInvitation(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/active/invitations/", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setInviteEmail("");
      setNotice("Wysłano zaproszenie.");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function createUser(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/active/members/", {
        method: "POST",
        body: JSON.stringify({ email: newUserEmail, role: newUserRole }),
      });
      setNewUserEmail("");
      setNotice("Konto zostało utworzone. Wysłano link i hasło tymczasowe na adres użytkownika.");
      await load();
    } catch (requestError) {
      const details = requestError instanceof RequestError ? requestError.fields.non_field_errors : null;
      setError(Array.isArray(details) ? details.map(String).join(" ") : apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function updateMember(member: Membership, isActive?: boolean) {
    setError("");
    setNotice("");
    setPending(true);
    try {
      const change = isActive === undefined ? { role: memberRoles[member.id] } : { is_active: isActive };
      await apiRequest(`/api/v1/organizations/active/members/${member.id}/`, {
        method: "PATCH",
        body: JSON.stringify(change),
      });
      setNotice("Zaktualizowano członkostwo.");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function invitationAction(invitation: Invitation, action: "resend" | "revoke" | "delete") {
    if (action === "delete" && !window.confirm(
      `Usunąć wpis zaproszenia dla ${invitation.email}? Nieprzyjęty link zostanie unieważniony. Dostęp przyjętego użytkownika pozostanie bez zmian.`,
    )) return;
    setError("");
    setNotice("");
    setPending(true);
    try {
      const base = `/api/v1/organizations/active/invitations/${invitation.id}/`;
      await apiRequest(action === "delete" ? base : `${base}${action}/`, {
        method: action === "delete" ? "DELETE" : "POST",
      });
      setNotice(action === "resend" ? "Ponownie wysłano zaproszenie."
        : action === "delete" ? "Usunięto wpis zaproszenia." : "Unieważniono zaproszenie.");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user || !organizations) {
    return <main className="app-loading" role="status">Ładowanie ustawień firmy…</main>;
  }

  const canManage = Boolean(organization && organization.role === "owner");
  const isOwner = organization?.role === "owner";
  const canManageOwner = isOwner || Boolean(user?.is_platform_admin);

  return (
    <div className="app-page">
      <main className="content-wrap">
        <div className="page-heading page-heading-row">
          <div>
            <p className="eyebrow">Ustawienia</p>
            <h1>Firma i członkowie</h1>
            <p className="intro">Zarządzaj informacjami firmy, dostępem zespołu i zaproszeniami.</p>
          </div>
          {organizations.organizations.length > 1 && (
            <label className="organization-switcher">
              <span>Aktywna firma</span>
              <select
                disabled={pending}
                onChange={(event) => void switchOrganization(event.target.value)}
                value={organization?.id ?? ""}
              >
                {!organization && <option value="">Wybierz firmę</option>}
                {organizations.organizations.map((item) => (
                  <option key={item.id} value={item.id}>{item.name}</option>
                ))}
              </select>
            </label>
          )}
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        {!organization ? (
          <section className="empty-card">
            <h2>Wybierz aktywną firmę</h2>
            <p>Wróć do listy firm i wybierz firmę, którą chcesz edytować.</p>
            <Link className="button button-primary" href="/app">Pokaż firmy</Link>
          </section>
        ) : (
          <>
            <section className="panel" aria-labelledby="company-roles-title">
              <h2 id="company-roles-title">Role i uprawnienia</h2>
              <dl className="role-descriptions">
                <div><dt>Administrator firmy</dt><dd>Zarządza ustawieniami firmy, zespołem i katalogiem. Tworzy, edytuje, archiwizuje i usuwa projekty oraz przydziela edytorów.</dd></div>
                <div><dt>Edytor projektu</dt><dd>Edytuje przypisane istniejące projekty, foldery, zadania i materiały. Nie tworzy ani nie usuwa projektów i nie zarządza firmą.</dd></div>
                <div><dt>Obserwator</dt><dd>Przegląda projekty i materiały firmy. Nie może wprowadzać zmian.</dd></div>
              </dl>
            </section>
            <section className="panel" aria-labelledby="company-info-title">
              <div className="section-heading">
                <div>
                  <h2 id="company-info-title">Informacje firmy</h2>
                  <p>Twoja rola: {roleName(organization.role)}</p>
                </div>
                <span className="subtle-meta">{organization.slug}</span>
              </div>
              <form className="settings-form" onSubmit={saveOrganization}>
                <label htmlFor="company-name">Nazwa firmy</label>
                <input disabled={!canManage} id="company-name" maxLength={200} onChange={(event) => setName(event.target.value)} required value={name} />
                <div className="form-grid">
                  <div>
                    <label htmlFor="company-locale">Język</label>
                    <input disabled={!canManage} id="company-locale" onChange={(event) => setLocale(event.target.value)} required value={locale} />
                  </div>
                  <div>
                    <label htmlFor="company-timezone">Strefa czasowa</label>
                    <input disabled={!canManage} id="company-timezone" onChange={(event) => setTimezone(event.target.value)} required value={timezone} />
                  </div>
                  <div>
                    <label htmlFor="company-currency">Domyślna waluta</label>
                    <input disabled={!canManage} id="company-currency" maxLength={3} onChange={(event) => setCurrency(event.target.value.toUpperCase())} required value={currency} />
                  </div>
                </div>
                {canManage ? <button className="button button-primary" disabled={pending} type="submit">Zapisz ustawienia</button> : <p className="form-hint">Tylko administrator firmy może edytować ustawienia firmy.</p>}
              </form>
            </section>

            {canManage && (
              <>
                <section className="panel" aria-labelledby="members-title">
                  <div className="section-heading">
                    <div>
                      <h2 id="members-title">Członkowie firmy</h2>
                      <p>Role określają dostęp do ustawień firmy i jej zawartości.</p>
                    </div>
                    <span className="count-badge">{members.length}</span>
                  </div>
                  <div className="table-scroll">
                    <table>
                      <thead><tr><th>Użytkownik</th><th>Rola</th><th>Status</th><th>Akcje</th></tr></thead>
                      <tbody>
                        {members.map((member) => (
                          <tr key={member.id}>
                            <td>
                              <strong>{member.first_name || member.last_name ? `${member.first_name} ${member.last_name}`.trim() : member.email}</strong>
                              <span className="table-subline">{member.email}{member.email_verified ? " · e-mail potwierdzony" : " · e-mail niepotwierdzony"}{member.must_change_password ? " · wymaga zmiany hasła" : ""}</span>
                            </td>
                            <td>
                              <select
                                aria-label={`Rola użytkownika ${member.email}`}
                                disabled={pending || (member.role === "owner" && !canManageOwner)}
                                onChange={(event) => setMemberRoles((current) => ({ ...current, [member.id]: event.target.value }))}
                                value={memberRoles[member.id] ?? member.role}
                              >
                                {roleChoices(canManageOwner).map(([role, label]) => <option key={role} value={role}>{label}</option>)}
                                {member.role === "owner" && !canManageOwner && <option value="owner">Właściciel firmy</option>}
                              </select>
                            </td>
                            <td><span className={`status-pill ${member.is_active ? "status-active" : "status-inactive"}`}>{member.is_active ? "Aktywny" : "Nieaktywny"}</span></td>
                            <td className="action-cell">
                              <button className="button button-small button-secondary" disabled={pending || memberRoles[member.id] === member.role} onClick={() => void updateMember(member)} type="button">Zapisz rolę</button>
                              <button className="button button-small button-quiet" disabled={pending || (member.role === "owner" && !canManageOwner)} onClick={() => void updateMember(member, !member.is_active)} type="button">{member.is_active ? "Wyłącz dostęp do firmy" : "Włącz dostęp do firmy"}</button>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                {user?.is_platform_admin && <section className="panel" aria-labelledby="create-user-title">
                  <div className="section-heading">
                    <div>
                      <h2 id="create-user-title">Utwórz konto użytkownika</h2>
                      <p>Użytkownik otrzyma e-mail z linkiem i hasłem tymczasowym. Przy pierwszym logowaniu ustawi własne hasło.</p>
                    </div>
                  </div>
                  <form className="settings-form" onSubmit={createUser}>
                    <label htmlFor="new-user-email">Adres e-mail</label>
                    <input id="new-user-email" autoComplete="email" onChange={(event) => setNewUserEmail(event.target.value)} required type="email" value={newUserEmail} />
                    <label htmlFor="new-user-role">Rola w firmie</label>
                    <select id="new-user-role" onChange={(event) => setNewUserRole(event.target.value)} value={newUserRole}>
                      {roleChoices(canManageOwner).map(([role, label]) => <option key={role} value={role}>{label}</option>)}
                    </select>
                    <button className="button button-primary" disabled={pending} type="submit">Utwórz konto</button>
                  </form>
                </section>}

                <section className="panel" aria-labelledby="invite-title">
                  <div className="section-heading">
                    <div>
                      <h2 id="invite-title">Zaproszenia</h2>
                      <p>Zaproszenia są jednorazowe i wygasają po 7 dniach.</p>
                    </div>
                  </div>
                  <form className="invite-form" onSubmit={createInvitation}>
                    <div>
                      <label htmlFor="invite-email">Adres e-mail</label>
                      <input id="invite-email" autoComplete="email" onChange={(event) => setInviteEmail(event.target.value)} required type="email" value={inviteEmail} />
                    </div>
                    <div>
                      <label htmlFor="invite-role">Rola</label>
                      <select id="invite-role" onChange={(event) => setInviteRole(event.target.value)} value={inviteRole}>
                        {roleChoices(canManageOwner).map(([role, label]) => <option key={role} value={role}>{label}</option>)}
                      </select>
                    </div>
                    <button className="button button-primary" disabled={pending} type="submit">Wyślij zaproszenie</button>
                  </form>
                  <details className="invitation-history" key={organization.id}>
                    <summary><span>Historia wysłanych zaproszeń</span><span className="invitation-count">{invitations.length}</span></summary>
                  {invitations.length ? (
                    <div className="table-scroll">
                      <table>
                        <thead><tr><th>E-mail</th><th>Rola</th><th>Status</th><th>Wysłano</th><th>Wygasa</th><th>Akcje</th></tr></thead>
                        <tbody>
                          {invitations.map((invitation) => (
                            <tr key={invitation.id}>
                              <td>{invitation.email}</td>
                              <td>{roleName(invitation.role)}</td>
                              <td>{invitationStatus(invitation.status)}</td>
                              <td>{new Date(invitation.created_at).toLocaleDateString("pl-PL")}</td>
                              <td>{new Date(invitation.expires_at).toLocaleDateString("pl-PL")}</td>
                              <td className="action-cell">
                                {invitation.status === "pending" && <button className="button button-small button-secondary" disabled={pending} onClick={() => void invitationAction(invitation, "resend")} type="button">Wyślij ponownie</button>}
                                {!['accepted', 'revoked'].includes(invitation.status) && <button className="button button-small button-quiet" disabled={pending} onClick={() => void invitationAction(invitation, "revoke")} type="button">Unieważnij</button>}
                                <button className="button button-small button-danger-quiet" disabled={pending} onClick={() => void invitationAction(invitation, "delete")} type="button">Usuń wpis</button>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : <p className="empty-inline">Nie ma jeszcze zaproszeń.</p>}
                  </details>
                </section>
              </>
            )}
          </>
        )}
      </main>
    </div>
  );
}

function roleChoices(isOwner: boolean): string[][] {
  return isOwner ? [["owner", "Administrator firmy"], ...roles] : roles;
}

function roleName(role: string) {
  const labels: Record<string, string> = {
    owner: "Administrator firmy",
    editor: "Edytor projektu",
    observer: "Obserwator",
  };
  return labels[role] ?? role;
}

function invitationStatus(status: string) {
  const labels: Record<string, string> = {
    pending: "Oczekuje",
    awaiting_email_confirmation: "Oczekuje na potwierdzenie",
    accepted: "Przyjęte",
    expired: "Wygasło",
    revoked: "Unieważnione",
  };
  return labels[status] ?? status;
}

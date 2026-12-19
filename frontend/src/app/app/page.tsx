"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { OrganizationMark } from "@/components/organization-mark";
import { notifyOrganizationChanged } from "@/lib/organization-events";
import type { AppUser } from "../app-nav";

type Organization = {
  id: string;
  name: string;
  slug: string;
  role: string;
  is_active: boolean;
  logo_url: string;
};

type OrganizationList = {
  active_organization_id: string | null;
  organizations: Organization[];
};

export default function AppHomePage() {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);
  const [data, setData] = useState<OrganizationList | null>(null);
  const [organizationName, setOrganizationName] = useState("");
  const [ownerEmail, setOwnerEmail] = useState("");
  const [logo, setLogo] = useState<File | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const [createOpen, setCreateOpen] = useState(false);
  const [companyTab, setCompanyTab] = useState<"active" | "archived">("active");

  const load = useCallback(async () => {
    try {
      const me = await apiRequest<{ user: AppUser }>("/api/v1/auth/me/");
      const organizations = await apiRequest<OrganizationList>(`/api/v1/organizations/${me.user.is_platform_admin ? "?include_archived=true" : ""}`);
      setUser(me.user);
      setData(organizations);
    } catch {
      router.replace("/login");
    }
  }, [router]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function createOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setError("");
    setNotice("");
    setPending(true);
    try {
      const body = new FormData();
      body.set("name", organizationName);
      body.set("owner_email", ownerEmail);
      if (logo) body.set("logo", logo);
      await apiRequest("/api/v1/organizations/platform/", {
        method: "POST",
        body,
      });
      setOrganizationName("");
      setOwnerEmail("");
      setLogo(null);
      form.reset();
      setCreateOpen(false);
      setNotice(ownerEmail ? "Firma została utworzona. Wysłaliśmy zaproszenie właścicielowi." : "Firma została utworzona.");
      await load();
      notifyOrganizationChanged();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function setOrganizationActive(organization: Organization, isActive: boolean) {
    const verb = isActive ? "przywrócić" : "zarchiwizować";
    if (!window.confirm(`Czy na pewno chcesz ${verb} firmę „${organization.name}”? ${isActive ? "Firma znów będzie dostępna." : "Firma zostanie zarchiwizowana, a dane pozostaną zachowane."}`)) return;
    setPending(true); setError(""); setNotice("");
    try {
      await apiRequest(`/api/v1/organizations/platform/${organization.id}/status/`, { method: "POST", body: JSON.stringify({ is_active: isActive }) });
      setNotice(isActive ? "Firma została przywrócona." : "Firma została zarchiwizowana.");
      await load();
      notifyOrganizationChanged();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  async function permanentlyDeleteOrganization(organization: Organization) {
    const name = window.prompt(`Trwałe usunięcie firmy „${organization.name}” usunie jej projekty, pliki i historię cen. Tej operacji nie można cofnąć. Wpisz dokładną nazwę firmy, aby potwierdzić.`);
    if (name === null) return;
    if (name !== organization.name) { setError("Nazwa firmy nie jest zgodna."); return; }
    setPending(true); setError(""); setNotice("");
    try {
      await apiRequest(`/api/v1/organizations/platform/${organization.id}/`, {
        method: "DELETE", body: JSON.stringify({ confirmation_name: name }),
      });
      setNotice("Firma została trwale usunięta.");
      await load();
      notifyOrganizationChanged();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  async function openOrganization(organizationId: string) {
    setError("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/switch/", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
      notifyOrganizationChanged();
      router.push("/app/projects");
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user || !data) {
    return <main className="app-loading" role="status">Ładowanie firm…</main>;
  }
  const visibleOrganizations = data.organizations.filter((organization) =>
    companyTab === "active" ? organization.is_active : !organization.is_active,
  );

  return (
    <div className="app-page">
      <main className="content-wrap company-directory">
        <div className="page-heading company-directory-heading">
          <div>
            <p className="eyebrow">Przestrzeń robocza</p>
            <h1>Twoje firmy</h1>
            <p className="intro">Wybierz firmę, aby przejść do jej przestrzeni roboczej.</p>
          </div>
          {user.is_platform_admin && <Link className="button button-secondary" href="/app/settings/accounts">Konta i uprawnienia</Link>}
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        {user.is_platform_admin && <div className="company-tabs" aria-label="Widok firm">
          <button aria-pressed={companyTab === "active"} onClick={() => setCompanyTab("active")} type="button">Aktywne firmy</button>
          <button aria-pressed={companyTab === "archived"} onClick={() => setCompanyTab("archived")} type="button">Zarchiwizowane firmy</button>
        </div>}
        {visibleOrganizations.length ? (
          <section aria-label="Lista firm" className="organization-grid">
            {visibleOrganizations.map((organization) => (
              <article className="organization-card" key={organization.id}>
                <OrganizationMark className="organization-card-mark" logoUrl={organization.logo_url} name={organization.name} />
                <div className="organization-card-copy">
                  <h2>{organization.name}</h2>
                  <p>{roleLabel(organization.role)}</p>
                  {!organization.is_active && <p className="organization-status">Zarchiwizowana</p>}
                </div>
                {organization.is_active && <button
                  className="button button-primary"
                  disabled={pending || !organization.is_active}
                  onClick={() => openOrganization(organization.id)}
                  type="button"
                >
                  Otwórz firmę
                </button>}
                {user.is_platform_admin && <details className="company-management">
                  <summary>Zarządzanie firmą</summary>
                  <div className="company-card-actions">
                    <button className="button button-quiet" disabled={pending} onClick={() => void setOrganizationActive(organization, !organization.is_active)} type="button">{organization.is_active ? "Archiwizuj" : "Przywróć"}</button>
                    <button className="button button-danger-quiet" disabled={pending} onClick={() => void permanentlyDeleteOrganization(organization)} type="button">Usuń permanentnie</button>
                  </div>
                </details>}
              </article>
            ))}
          </section>
        ) : (
          companyTab === "archived" ? <section className="empty-card"><h2>Brak zarchiwizowanych firm</h2></section> : <section className="empty-card">
            <h2>Nie masz jeszcze dostępu do firmy</h2>
            <p>Poproś administratora firmy o zaproszenie na ten adres e-mail.</p>
          </section>
        )}

        {user.is_platform_admin && (
          <section className="panel platform-panel">
            <button
              aria-expanded={createOpen}
              aria-controls="create-company-form"
              className="button button-secondary"
              onClick={() => setCreateOpen(!createOpen)}
              type="button"
            >{createOpen ? "Zwiń formularz tworzenia firmy" : "+ Utwórz firmę"}</button>
            <form className="inline-form" hidden={!createOpen} id="create-company-form" onSubmit={createOrganization}>
              <p>Formularz jest dostępny dla administratora platformy.</p>
              <label className="visually-hidden" htmlFor="organization-name">Nazwa firmy</label>
              <input
                id="organization-name"
                maxLength={200}
                onChange={(event) => setOrganizationName(event.target.value)}
                placeholder="Nazwa firmy"
                required
                value={organizationName}
              />
              <label className="organization-logo-field" htmlFor="organization-logo">Logo firmy <span>PNG, JPG lub WebP · maks. 2 MB</span></label>
              <input accept="image/png,image/jpeg,image/webp" id="organization-logo" onChange={(event) => setLogo(event.target.files?.[0] ?? null)} type="file" />
              {logo && <span className="organization-logo-name">{logo.name}</span>}
              <label className="visually-hidden" htmlFor="organization-owner-email">
                E-mail właściciela firmy
              </label>
              <input
                id="organization-owner-email"
                autoComplete="email"
                onChange={(event) => setOwnerEmail(event.target.value)}
                placeholder="E-mail właściciela (opcjonalnie)"
                type="email"
                value={ownerEmail}
              />
              <button className="button button-secondary" disabled={pending} type="submit">
                Utwórz firmę
              </button>
            </form>
          </section>
        )}

        <p className="help-line">Zalogowano jako {user.email}. <Link href="/app/account">Ustawienia konta</Link></p>
      </main>
    </div>
  );
}

function roleLabel(role: string) {
  const labels: Record<string, string> = {
    owner: "Administrator firmy",
    editor: "Edytor projektu",
    observer: "Obserwator",
  };
  return labels[role] ?? role;
}

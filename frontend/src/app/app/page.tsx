"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { AppNav, type AppUser } from "../app-nav";

type Organization = {
  id: string;
  name: string;
  slug: string;
  role: string;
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
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, organizations] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<OrganizationList>("/api/v1/organizations/"),
      ]);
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
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/platform/", {
        method: "POST",
        body: JSON.stringify({ name: organizationName, owner_email: ownerEmail }),
      });
      setOrganizationName("");
      setOwnerEmail("");
      setNotice(ownerEmail ? "Firma została utworzona. Wysłaliśmy zaproszenie właścicielowi." : "Firma została utworzona.");
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  async function openOrganization(organizationId: string) {
    setError("");
    setPending(true);
    try {
      await apiRequest("/api/v1/organizations/switch/", {
        method: "POST",
        body: JSON.stringify({ organization_id: organizationId }),
      });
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

  return (
    <div className="app-page">
      <AppNav user={user} />
      <main className="content-wrap">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Przestrzeń robocza</p>
            <h1>Twoje firmy</h1>
            <p className="intro">Wybierz firmę, aby przejść do jej ustawień i zespołu.</p>
          </div>
        </div>

        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        {data.organizations.length ? (
          <section aria-label="Lista firm" className="organization-grid">
            {data.organizations.map((organization) => (
              <article className="organization-card" key={organization.id}>
                <div className="organization-card-mark" aria-hidden="true">{organization.name.slice(0, 1).toUpperCase()}</div>
                <div className="organization-card-copy">
                  <h2>{organization.name}</h2>
                  <p>{roleLabel(organization.role)}</p>
                </div>
                <button
                  className="button button-primary"
                  disabled={pending}
                  onClick={() => openOrganization(organization.id)}
                  type="button"
                >
                  Otwórz firmę
                </button>
              </article>
            ))}
          </section>
        ) : (
          <section className="empty-card">
            <h2>Nie masz jeszcze dostępu do firmy</h2>
            <p>Poproś administratora firmy o zaproszenie na ten adres e-mail.</p>
          </section>
        )}

        {user.is_platform_admin && (
          <section className="panel platform-panel">
            <div>
              <h2>Utwórz firmę</h2>
              <p>Operacja dostępna dla administratora platformy.</p>
            </div>
            <form className="inline-form" onSubmit={createOrganization}>
              <label className="visually-hidden" htmlFor="organization-name">Nazwa firmy</label>
              <input
                id="organization-name"
                maxLength={200}
                onChange={(event) => setOrganizationName(event.target.value)}
                placeholder="Nazwa firmy"
                required
                value={organizationName}
              />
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
    owner: "Właściciel firmy",
    admin: "Administrator firmy",
    project_manager: "Kierownik projektu",
    editor: "Edytor",
    observer: "Obserwator",
  };
  return labels[role] ?? role;
}

"use client";

import { type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest, RequestError } from "@/lib/api";

type Membership = {
  id: string;
  organization_id: string;
  organization_name: string;
  role: string;
  is_active: boolean;
};

type Account = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_active: boolean;
  is_platform_admin: boolean;
  can_delete: boolean;
  email_verified: boolean;
  must_change_password: boolean;
  memberships: Membership[];
};

const roles = [
  ["owner", "Administrator firmy"],
  ["editor", "Edytor projektu"],
  ["observer", "Obserwator"],
];

const endpoint = "/api/v1/auth/platform/accounts/";

export default function AccountsPage() {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);

  const load = useCallback(async () => {
    const data = await apiRequest<{ accounts: Account[] }>(endpoint);
    setAccounts(data.accounts);
  }, []);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void load().catch((requestError: unknown) => setError(accountErrorMessage(requestError)));
    }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function mutate(path: string, method: string, body: Record<string, unknown>, message: string) {
    setPending(true);
    setError("");
    setNotice("");
    try {
      const result = await apiRequest<{ notification_sent?: boolean | null } | undefined>(path, { method, body: JSON.stringify(body) });
      await load();
      setNotice(result?.notification_sent === false
        ? `${method === "DELETE" ? "Konto usunięto" : "Konto zablokowano"}, ale nie udało się wysłać powiadomienia e-mail. Sprawdź SMTP.`
        : message);
      return true;
    } catch (requestError) {
      setError(accountErrorMessage(requestError));
      return false;
    } finally {
      setPending(false);
    }
  }

  const filtered = accounts?.filter((account) =>
    `${account.email} ${account.first_name} ${account.last_name}`.toLocaleLowerCase("pl-PL")
      .includes(search.toLocaleLowerCase("pl-PL").trim()),
  );

  return (
    <div className="app-page">
      <main className="content-wrap account-management-page">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Administracja platformy</p>
            <h1>Konta i uprawnienia</h1>
            <p className="intro">Zarządzaj kontami, dostępem do firm i ustawieniami logowania.</p>
          </div>
        </div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        <TestEmailForm />
        <label className="account-search">
          <span>Szukaj konta</span>
          <input onChange={(event) => setSearch(event.target.value)} placeholder="E-mail lub imię i nazwisko" value={search} />
        </label>
        {!accounts && !error && <p role="status">Ładowanie kont…</p>}
        {filtered?.length === 0 && <p className="empty-inline">Brak pasujących kont.</p>}
        <section className="account-list" aria-label="Konta użytkowników">
          {filtered?.map((account) => (
            <article className="account-management-card" key={account.id}>
              <button
                aria-expanded={selected === account.id}
                className="account-card-toggle"
                onClick={() => setSelected(selected === account.id ? null : account.id)}
                type="button"
              >
                <span className="account-initial" aria-hidden="true">{(account.first_name || account.email)[0].toUpperCase()}</span>
                <span className="account-card-identity">
                  <strong>{[account.first_name, account.last_name].filter(Boolean).join(" ") || account.email}</strong>
                  <small>{account.email}{account.is_platform_admin ? " · Administrator platformy" : ""}</small>
                </span>
                <span className={`status-pill ${account.is_active ? "status-active" : "status-inactive"}`}>
                  {account.is_active ? "Aktywne" : "Wyłączone"}
                </span>
                <span aria-hidden="true">{selected === account.id ? "−" : "+"}</span>
              </button>
              {selected === account.id && (
                <AccountEditor account={account} mutate={mutate} pending={pending} />
              )}
            </article>
          ))}
        </section>
      </main>
    </div>
  );
}

function TestEmailForm() {
  const [email, setEmail] = useState("");
  const [pending, setPending] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function send(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setNotice("");
    setError("");
    try {
      const response = await apiRequest<{ message: string }>("/api/v1/auth/platform/test-email/", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setNotice(`${response.message} Sprawdź skrzynkę odbiorcy.`);
    } catch (requestError) {
      setError(accountErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <details className="company-management panel">
      <summary>Testowy e-mail</summary>
      <p>Wyślij zwykłą wiadomość tekstową bez linków i haseł.</p>
      <form className="settings-form" onSubmit={(event) => void send(event)}>
        <label>Adres odbiorcy<input autoComplete="email" onChange={(event) => setEmail(event.target.value)} required type="email" value={email} /></label>
        <button className="button button-secondary" disabled={pending} type="submit">{pending ? "Wysyłanie…" : "Wyślij testowy e-mail"}</button>
      </form>
      {notice && <p className="notice" role="status">{notice}</p>}
      {error && <p className="form-error" role="alert">{error}</p>}
    </details>
  );
}

function AccountEditor({ account, mutate, pending }: {
  account: Account;
  mutate: (path: string, method: string, body: Record<string, unknown>, message: string) => Promise<boolean>;
  pending: boolean;
}) {
  const [email, setEmail] = useState(account.email);
  const [firstName, setFirstName] = useState(account.first_name);
  const [lastName, setLastName] = useState(account.last_name);
  const [active, setActive] = useState(account.is_active);
  const [admin, setAdmin] = useState(account.is_platform_admin);
  const [confirmEmail, setConfirmEmail] = useState(false);
  const [password, setPassword] = useState("");
  const [deleteEmail, setDeleteEmail] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const path = `${endpoint}${account.id}/`;

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await mutate(path, "PATCH", {
      email, first_name: firstName, last_name: lastName,
      ...(active !== account.is_active ? { is_active: active } : {}),
      ...(admin !== account.is_platform_admin ? { is_platform_admin: admin } : {}),
      confirm_email: confirmEmail,
    }, "Zapisano ustawienia konta.");
    setConfirmEmail(false);
  }

  return (
    <div className="account-editor">
      <form className="settings-form" onSubmit={(event) => void save(event)}>
        <h2>Ustawienia konta</h2>
        <label>Imię<input onChange={(event) => setFirstName(event.target.value)} value={firstName} /></label>
        <label>Nazwisko<input onChange={(event) => setLastName(event.target.value)} value={lastName} /></label>
        <label>E-mail<input onChange={(event) => { setEmail(event.target.value); setConfirmEmail(false); }} required type="email" value={email} /></label>
        {email !== account.email && <label className="checkbox-line"><input checked={confirmEmail} onChange={(event) => setConfirmEmail(event.target.checked)} required type="checkbox" /> Potwierdzam poprawność nowego adresu e-mail</label>}
        <label className="checkbox-line"><input checked={active} onChange={(event) => setActive(event.target.checked)} type="checkbox" /> Konto aktywne na platformie</label>
        <label className="checkbox-line"><input checked={admin} onChange={(event) => setAdmin(event.target.checked)} type="checkbox" /> Administrator platformy</label>
        <button className="button button-primary" disabled={pending} type="submit">Zapisz ustawienia</button>
      </form>
      <section className="account-editor-section">
        <h2>Dostęp do firm</h2>
        {account.memberships.length === 0 && <p className="empty-inline">Brak członkostw.</p>}
        {account.memberships.map((member) => <MembershipEditor key={member.id} member={member} path={path} mutate={mutate} pending={pending} />)}
      </section>
      <section className="account-editor-section">
        <h2>Hasło tymczasowe</h2>
        <p>Hasło i link do logowania zostaną wysłane e-mailem. Użytkownik zmieni hasło przy następnym logowaniu.</p>
        <form className="settings-form" onSubmit={(event) => {
          event.preventDefault();
          void mutate(path, "PATCH", { new_password: password }, "Ustawiono hasło tymczasowe. Sesje konta zostały unieważnione.")
            .then((ok) => { if (ok) setPassword(""); });
        }}>
          <label>Nowe hasło tymczasowe<input autoComplete="new-password" minLength={10} onChange={(event) => setPassword(event.target.value)} required type="password" value={password} /></label>
          <button className="button button-secondary" disabled={pending || !account.is_active} type="submit">Ustaw i wyślij hasło</button>
        </form>
      </section>
      <section className="account-editor-section">
        {!account.can_delete && <p>Konta administratora są chronione przed trwałym usunięciem.</p>}
        {account.can_delete && <button className="button button-danger-quiet" onClick={() => setDeleteOpen(!deleteOpen)} type="button">Usuń konto permanentnie</button>}
        {account.can_delete && deleteOpen && <form className="settings-form" onSubmit={(event) => {
          event.preventDefault();
          void mutate(path, "DELETE", { confirmation_email: deleteEmail }, "Konto usunięto. Wysłano powiadomienie e-mail.");
        }}>
          <p>Usunięcie odbierze dostęp do wszystkich firm. Projekty i historia cen pozostaną zachowane. Wpisz {account.email}, aby potwierdzić.</p>
          <label>Adres e-mail konta<input onChange={(event) => setDeleteEmail(event.target.value)} required type="email" value={deleteEmail} /></label>
          <button className="button button-danger-quiet" disabled={pending || deleteEmail !== account.email} type="submit">Potwierdź trwałe usunięcie</button>
        </form>}
      </section>
    </div>
  );
}

function MembershipEditor({ member, path, mutate, pending }: {
  member: Membership;
  path: string;
  mutate: (path: string, method: string, body: Record<string, unknown>, message: string) => Promise<boolean>;
  pending: boolean;
}) {
  const [role, setRole] = useState(member.role);
  return (
    <div className="account-membership">
      <strong>{member.organization_name}</strong>
      <select aria-label={`Rola w firmie ${member.organization_name}`} onChange={(event) => setRole(event.target.value)} value={role}>
        {roles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select>
      <button className="button button-secondary" disabled={pending || role === member.role} onClick={() => void mutate(`${path}memberships/${member.id}/`, "PATCH", { role }, "Zapisano rolę w firmie.")} type="button">Zapisz rolę</button>
      <button className="button button-quiet" disabled={pending} onClick={() => void mutate(`${path}memberships/${member.id}/`, "PATCH", { is_active: !member.is_active }, "Zmieniono dostęp do firmy.")} type="button">{member.is_active ? "Wyłącz dostęp" : "Włącz dostęp"}</button>
    </div>
  );
}

function accountErrorMessage(error: unknown): string {
  if (error instanceof RequestError) {
    const details = Object.values(error.fields).flatMap((value) =>
      Array.isArray(value) ? value.map(String) : [],
    );
    if (details.length) return details.join(" ");
  }
  return apiErrorMessage(error);
}

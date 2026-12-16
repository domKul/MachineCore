"use client";

import { warehouseReturnPath } from "@/lib/warehouse-qr";
import { loginRoute } from "@/lib/login-route";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type FormEvent, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { useUpdateAuthUser } from "@/lib/auth-user-context";
import type { AppUser } from "../../app-nav";

export default function AccountPage() {
  const router = useRouter();
  const updateAuthUser = useUpdateAuthUser();
  const [user, setUser] = useState<AppUser | null>(null);
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  useEffect(() => {
    apiRequest<{ user: AppUser }>("/api/v1/auth/me/")
      .then((response) => setUser(response.user))
      .catch(() => { router.replace("/login"); });
  }, [router]);

  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    try {
      const result = await apiRequest<{ user: AppUser }>("/api/v1/auth/password/change/", {
        method: "POST",
        body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setNotice("Hasło zostało zmienione.");
      setUser(result.user);
      updateAuthUser(result.user);
      if (user?.must_change_password && !result.user.must_change_password) {
        const next = warehouseReturnPath(new URLSearchParams(window.location.search).get("next"));
        router.replace(next ?? loginRoute(false));
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  if (!user) return <main className="app-loading" role="status">Ładowanie konta…</main>;

  return (
    <div className="app-page">
      <main className="content-wrap narrow-content">
        <div className="page-heading">
          <div>
            <p className="eyebrow">Moje konto</p>
            <h1>Bezpieczeństwo</h1>
            <p className="intro">Adres e-mail konta: {user.email}</p>
          </div>
        </div>
        <section className="panel">
          {user.must_change_password && <p className="notice" role="status">Administrator utworzył Twoje konto. Zmień hasło, aby rozpocząć pracę.</p>}
          <h2>Zmień hasło</h2>
          <form className="form-stack account-form" onSubmit={changePassword}>
            <label htmlFor="current-password">Aktualne hasło</label>
            <input id="current-password" autoComplete="current-password" onChange={(event) => setCurrentPassword(event.target.value)} required type="password" value={currentPassword} />
            <label htmlFor="new-password">Nowe hasło</label>
            <input id="new-password" autoComplete="new-password" minLength={10} onChange={(event) => setNewPassword(event.target.value)} required type="password" value={newPassword} />
            {error && <p className="form-error" role="alert">{error}</p>}
            {notice && <p className="notice" role="status">{notice}</p>}
            <button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : "Zapisz nowe hasło"}</button>
          </form>
        </section>
        <Link className="subtle-link" href="/app">Wróć do firm</Link>
      </main>
    </div>
  );
}

"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";

import { apiRequest } from "@/lib/api";

export default function AcceptInvitationPage() {
  const router = useRouter();
  const [token] = useState(() =>
    typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("token") ?? "",
  );
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await apiRequest("/api/v1/invitations/accept/", {
        method: "POST",
        body: JSON.stringify({ token, password }),
      });
      router.replace("/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zaakceptować zaproszenia.");
    } finally {
      setBusy(false);
    }
  }

  const loginNext = `/invite/accept?token=${encodeURIComponent(token)}`;

  return (
    <main className="auth-shell">
      <Link className="brand auth-brand" href="/"><span className="brand-mark">M</span><span>MachineCore</span></Link>
      <section className="auth-card">
        <p className="eyebrow">Zaproszenie</p>
        <h1>Dołącz do organizacji</h1>
        <p className="auth-intro">Utwórz hasło dla zaproszonego adresu e-mail. Jeśli masz już konto, zaloguj się i otwórz zaproszenie ponownie.</p>
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label>Nowe hasło<input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} required /></label>
          <button className="button button-primary button-wide" type="submit" disabled={busy || !token}>{busy ? "Akceptowanie…" : "Utwórz konto i dołącz"}</button>
        </form>
        <div className="auth-links"><Link href={`/login?next=${encodeURIComponent(loginNext)}`}>Mam już konto</Link></div>
      </section>
      <footer>Zaproszenie jest jednorazowe i wygasa po 7 dniach.</footer>
    </main>
  );
}

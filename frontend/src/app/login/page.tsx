"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

export default function LoginPage() {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await apiRequest("/api/v1/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      const next = new URLSearchParams(window.location.search).get("next");
      window.location.assign(next?.startsWith("/") && !next.startsWith("//") ? next : "/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się zalogować.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-shell">
      <Link className="brand auth-brand" href="/">
        <span className="brand-mark" aria-hidden="true">M</span><span>MachineCore</span>
      </Link>
      <section className="auth-card">
        <p className="eyebrow">Bezpieczny dostęp</p>
        <h1>Zaloguj się</h1>
        <p className="auth-intro">Użyj adresu e-mail powiązanego z Twoim zaproszeniem lub kontem.</p>
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label>Adres e-mail<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <label>Hasło<input type="password" autoComplete="current-password" value={password} onChange={(event) => setPassword(event.target.value)} required /></label>
          <button className="button button-primary button-wide" type="submit" disabled={busy}>{busy ? "Logowanie…" : "Zaloguj się"}</button>
        </form>
        <div className="auth-links">
          <Link href="/password-reset">Nie pamiętasz hasła?</Link>
          <Link href="/email-verification">Potwierdź adres e-mail</Link>
        </div>
        <p className="signup-note">Konta są tworzone przez administratora lub zaproszenie. Rejestracja publiczna jest wyłączona.</p>
      </section>
      <footer>MachineCore · pl-PL · Europe/Warsaw</footer>
    </main>
  );
}

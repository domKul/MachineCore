"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

export default function PasswordResetPage() {
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setNotice("");
    setError("");
    try {
      const result = await apiRequest<{ detail: string }>("/api/v1/auth/password/reset/", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setNotice(result.detail);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się wysłać wiadomości.");
    }
  }

  return (
    <main className="auth-shell">
      <Link className="brand auth-brand" href="/login"><span className="brand-mark">M</span><span>MachineCore</span></Link>
      <section className="auth-card">
        <p className="eyebrow">Odzyskiwanie konta</p><h1>Reset hasła</h1>
        <p className="auth-intro">Podaj adres e-mail konta. Jeśli istnieje, wyślemy link do ustawienia nowego hasła.</p>
        {notice && <p className="notice notice-success" role="status">{notice}</p>}
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label>Adres e-mail<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>
          <button className="button button-primary button-wide" type="submit">Wyślij instrukcję</button>
        </form>
        <div className="auth-links"><Link href="/login">Wróć do logowania</Link></div>
      </section>
    </main>
  );
}

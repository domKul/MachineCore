"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

export default function ConfirmPasswordResetPage() {
  const [uid] = useState(() =>
    typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("uid") ?? "",
  );
  const [token] = useState(() =>
    typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("token") ?? "",
  );
  const [password, setPassword] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      const result = await apiRequest<{ detail: string }>("/api/v1/auth/password/reset/confirm/", {
        method: "POST",
        body: JSON.stringify({ uid, token, new_password: password }),
      });
      setNotice(result.detail);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się ustawić hasła.");
    }
  }

  return (
    <main className="auth-shell">
      <Link className="brand auth-brand" href="/login"><span className="brand-mark">M</span><span>MachineCore</span></Link>
      <section className="auth-card">
        <p className="eyebrow">Odzyskiwanie konta</p><h1>Ustaw nowe hasło</h1>
        {notice && <p className="notice notice-success" role="status">{notice}</p>}
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label>Nowe hasło<input type="password" autoComplete="new-password" value={password} onChange={(event) => setPassword(event.target.value)} minLength={10} required /></label>
          <button className="button button-primary button-wide" type="submit" disabled={!uid || !token}>Zapisz nowe hasło</button>
        </form>
        <div className="auth-links"><Link href="/login">Przejdź do logowania</Link></div>
      </section>
    </main>
  );
}

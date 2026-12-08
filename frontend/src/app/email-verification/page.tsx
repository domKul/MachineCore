"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { apiRequest } from "@/lib/api";

export default function EmailVerificationPage() {
  const [token] = useState(() =>
    typeof window === "undefined" ? "" : new URLSearchParams(window.location.search).get("token") ?? "",
  );
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      if (token) {
        const result = await apiRequest<{ detail: string }>("/api/v1/auth/email-verification/confirm/", {
          method: "POST",
          body: JSON.stringify({ token }),
        });
        setNotice(result.detail);
      } else {
        const result = await apiRequest<{ detail: string }>("/api/v1/auth/email-verification/request/", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setNotice(result.detail);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Nie udało się potwierdzić adresu.");
    }
  }

  return (
    <main className="auth-shell">
      <Link className="brand auth-brand" href="/login"><span className="brand-mark">M</span><span>MachineCore</span></Link>
      <section className="auth-card">
        <p className="eyebrow">Weryfikacja adresu</p><h1>{token ? "Potwierdź e-mail" : "Wyślij link potwierdzający"}</h1>
        {notice && <p className="notice notice-success" role="status">{notice}</p>}
        {error && <p className="notice notice-error" role="alert">{error}</p>}
        <form className="auth-form" onSubmit={submit}>
          {!token && <label>Adres e-mail<input type="email" autoComplete="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></label>}
          <button className="button button-primary button-wide" type="submit">{token ? "Potwierdź adres" : "Wyślij wiadomość"}</button>
        </form>
        <div className="auth-links"><Link href="/login">Wróć do logowania</Link></div>
      </section>
    </main>
  );
}

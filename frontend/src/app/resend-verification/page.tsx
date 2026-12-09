"use client";

import Link from "next/link";
import { FormEvent, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";

export default function ResendVerificationPage() {
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      const response = await apiRequest<{ message: string }>("/api/v1/auth/email/resend-verification/", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setMessage(response.message);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="resend-title">
        <p className="eyebrow">Potwierdzenie konta</p>
        <h1 id="resend-title">Wyślij link ponownie</h1>
        <p className="intro">Jeśli konto oczekuje na potwierdzenie, wyślemy nową wiadomość.</p>
        <form className="form-stack" onSubmit={submit}>
          <label htmlFor="email">Adres e-mail</label>
          <input id="email" autoComplete="email" onChange={(event) => setEmail(event.target.value)} required type="email" value={email} />
          {error && <p className="form-error" role="alert">{error}</p>}
          {message && <p className="notice" role="status">{message}</p>}
          <button className="button button-primary" disabled={pending} type="submit">
            {pending ? "Wysyłanie…" : "Wyślij link"}
          </button>
        </form>
        <Link className="subtle-link" href="/login">Wróć do logowania</Link>
      </section>
    </main>
  );
}

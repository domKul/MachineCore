"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";

export function VerifyEmailAction() {
  const token = useSearchParams().get("token") ?? "";
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function verify() {
    setPending(true);
    setError("");
    try {
      const response = await apiRequest<{ message: string }>("/api/v1/auth/email/verify/", {
        method: "POST",
        body: JSON.stringify({ token }),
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
      <section className="auth-card" aria-labelledby="verify-title">
        <p className="eyebrow">Potwierdzenie konta</p>
        <h1 id="verify-title">Potwierdź adres e-mail</h1>
        {!token ? <p className="form-error" role="alert">Brakuje tokenu potwierdzającego.</p> : null}
        {message ? <p className="notice" role="status">{message}</p> : null}
        {error ? <p className="form-error" role="alert">{error}</p> : null}
        {token && !message ? (
          <button className="button button-primary" disabled={pending} onClick={verify} type="button">
            {pending ? "Potwierdzanie…" : "Potwierdź adres"}
          </button>
        ) : null}
        <Link className="subtle-link" href="/login">Wróć do logowania</Link>
      </section>
    </main>
  );
}

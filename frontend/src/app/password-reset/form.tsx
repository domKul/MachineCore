"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";

export function PasswordResetForm() {
  const search = useSearchParams();
  const uid = search.get("uid");
  const token = search.get("token");
  const [email, setEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      if (uid && token) {
        const response = await apiRequest<{ message: string }>("/api/v1/auth/password-reset/confirm/", {
          method: "POST",
          body: JSON.stringify({ uid, token, new_password: newPassword }),
        });
        setMessage(response.message);
      } else {
        const response = await apiRequest<{ message: string }>("/api/v1/auth/password-reset/", {
          method: "POST",
          body: JSON.stringify({ email }),
        });
        setMessage(response.message);
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card" aria-labelledby="reset-title">
        <p className="eyebrow">Bezpieczeństwo konta</p>
        <h1 id="reset-title">{uid && token ? "Ustaw nowe hasło" : "Zmień zapomniane hasło"}</h1>
        {message ? (
          <div className="notice" role="status">
            <p>{message}</p>
            <Link className="button button-primary" href="/login">Przejdź do logowania</Link>
          </div>
        ) : (
          <form className="form-stack" onSubmit={submit}>
            {uid && token ? (
              <>
                <label htmlFor="new-password">Nowe hasło</label>
                <input id="new-password" autoComplete="new-password" minLength={10} onChange={(event) => setNewPassword(event.target.value)} required type="password" value={newPassword} />
              </>
            ) : (
              <>
                <p className="intro">Jeśli konto istnieje, wyślemy instrukcje na przypisany adres e-mail.</p>
                <label htmlFor="email">Adres e-mail</label>
                <input id="email" autoComplete="email" onChange={(event) => setEmail(event.target.value)} required type="email" value={email} />
              </>
            )}
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="button button-primary" disabled={pending} type="submit">
              {pending ? "Zapisywanie…" : uid && token ? "Ustaw hasło" : "Wyślij instrukcje"}
            </button>
          </form>
        )}
        <Link className="subtle-link" href="/login">Wróć do logowania</Link>
      </section>
    </main>
  );
}

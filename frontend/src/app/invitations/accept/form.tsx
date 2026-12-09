"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";

export function InvitationAcceptForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    try {
      const response = await apiRequest<{ message: string }>("/api/v1/auth/invitations/accept/", {
        method: "POST",
        body: JSON.stringify({ token, first_name: firstName, last_name: lastName, password }),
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
      <section className="auth-card" aria-labelledby="invite-title">
        <p className="eyebrow">Zaproszenie do firmy</p>
        <h1 id="invite-title">Dołącz do MachineCore</h1>
        {message ? (
          <div className="notice" role="status">
            <p>{message}</p>
            <Link className="button button-primary" href="/login">Przejdź do logowania</Link>
          </div>
        ) : token ? (
          <form className="form-stack" onSubmit={submit}>
            <label htmlFor="first-name">Imię <span className="optional">(opcjonalnie)</span></label>
            <input id="first-name" autoComplete="given-name" onChange={(event) => setFirstName(event.target.value)} value={firstName} />
            <label htmlFor="last-name">Nazwisko <span className="optional">(opcjonalnie)</span></label>
            <input id="last-name" autoComplete="family-name" onChange={(event) => setLastName(event.target.value)} value={lastName} />
            <label htmlFor="new-password">Utwórz hasło</label>
            <input id="new-password" autoComplete="new-password" minLength={10} onChange={(event) => setPassword(event.target.value)} required type="password" value={password} />
            {error && <p className="form-error" role="alert">{error}</p>}
            <button className="button button-primary" disabled={pending} type="submit">
              {pending ? "Wysyłanie…" : "Przyjmij zaproszenie"}
            </button>
          </form>
        ) : (
          <p className="form-error" role="alert">Link zaproszenia jest nieprawidłowy lub wygasł.</p>
        )}
        <Link className="subtle-link" href="/login">Wróć do logowania</Link>
      </section>
    </main>
  );
}

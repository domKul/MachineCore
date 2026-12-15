"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { BrandMark } from "@/components/brand-mark";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    try {
      const result = await apiRequest<{ user: { must_change_password: boolean } }>("/api/v1/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password }),
      });
      router.replace(result.user.must_change_password ? "/app/account" : "/app");
      router.refresh();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="auth-page auth-login-page">
      <section className="auth-card" aria-labelledby="login-title">
        <Link className="brand" href="/" aria-label="MachineCore">
          <BrandMark />
          <span>MachineCore</span>
        </Link>
        <p className="eyebrow">Przestrzeń projektowa</p>
        <h1 id="login-title">Zaloguj się</h1>
        <p className="intro">Zaloguj się na konto zaproszone lub utworzone przez administratora.</p>
        <form className="form-stack" onSubmit={submit}>
          <label htmlFor="email">Adres e-mail</label>
          <input
            autoComplete="username"
            id="email"
            name="email"
            onChange={(event) => setEmail(event.target.value)}
            required
            type="email"
            value={email}
          />
          <label htmlFor="password">Hasło</label>
          <input
            autoComplete="current-password"
            id="password"
            name="password"
            onChange={(event) => setPassword(event.target.value)}
            required
            type="password"
            value={password}
          />
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button button-primary" disabled={pending} type="submit">
            {pending ? "Logowanie…" : "Zaloguj się"}
          </button>
        </form>
        <div className="auth-links">
          <Link href="/password-reset">Nie pamiętasz hasła?</Link>
          <Link href="/resend-verification">Wyślij ponownie link potwierdzający</Link>
        </div>
        <p className="form-hint">Konto tworzy administrator firmy. Jeśli otrzymałeś hasło początkowe, po zalogowaniu ustawisz własne.</p>
      </section>
    </main>
  );
}

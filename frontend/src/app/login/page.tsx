"use client";

import { warehouseReturnPath } from "@/lib/warehouse-qr";
import { loginRoute } from "@/lib/login-route";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { BrandMark } from "@/components/brand-mark";

const REMEMBERED_EMAIL_KEY = "machinecore.rememberedEmail";

function storeRememberedEmail(email: string | null) {
  try {
    if (email) window.localStorage.setItem(REMEMBERED_EMAIL_KEY, email);
    else window.localStorage.removeItem(REMEMBERED_EMAIL_KEY);
  } catch {
    // Login remains available when browser storage is disabled.
  }
}

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [rememberMe, setRememberMe] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [isEnteringApp, setIsEnteringApp] = useState(false);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      try {
        const savedEmail = window.localStorage.getItem(REMEMBERED_EMAIL_KEY);
        if (savedEmail) {
          setEmail(savedEmail);
          setRememberMe(true);
        }
      } catch {
        // Browser storage may be unavailable.
      }
    }, 0);
    return () => window.clearTimeout(timer);
  }, []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setPending(true);
    try {
      const result = await apiRequest<{ user: { must_change_password: boolean } }>("/api/v1/auth/login/", {
        method: "POST",
        body: JSON.stringify({ email, password, remember_me: rememberMe }),
      });
      storeRememberedEmail(rememberMe ? email.trim() : null);
      if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
        setIsEnteringApp(true);
        await new Promise((resolve) => window.setTimeout(resolve, 620));
      }
      const next = warehouseReturnPath(new URLSearchParams(window.location.search).get("next"));
      const destination = next ? (result.user.must_change_password ? `/app/account?next=${encodeURIComponent(next)}` : next) : loginRoute(result.user.must_change_password);
      router.replace(destination);
      router.refresh();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    } finally {
      setPending(false);
    }
  }

  return (
    <main className={`auth-page auth-login-page${pending ? " is-authenticating" : ""}${isEnteringApp ? " is-entering" : ""}`}>
      <div className="auth-login-visual" aria-hidden="true">
        <div className="auth-login-visual-heading">
          <p className="auth-login-visual-eyebrow"><span /> WIDOK PROJEKTU</p>
          <h2>Wszystko, co ważne,<br /><span>w jednym układzie.</span></h2>
          <p>Mapa łączy teczki, zadania i dokumenty w czytelną całość.</p>
        </div>
        <div className="auth-login-map">
          <svg className="auth-login-map-links" viewBox="0 0 640 420" preserveAspectRatio="none">
            <path className="auth-map-link" d="M320 198 C260 143 205 91 120 62" />
            <path className="auth-map-link auth-map-link-blue" d="M320 198 C380 143 435 91 520 62" />
            <path className="auth-map-link auth-map-link-blue" d="M320 222 C255 278 200 330 120 358" />
            <path className="auth-map-link" d="M320 222 C385 278 440 330 520 358" />
          </svg>
          <div className="auth-map-node auth-map-node-project">
            <span className="auth-map-project-icon">⌘</span>
            <span className="auth-map-project-copy"><small>PROJEKT</small><strong>Modernizacja linii</strong></span>
            <strong className="auth-map-project-progress">72%</strong>
            <span className="auth-map-progress-track"><i /></span>
          </div>
          <div className="auth-map-node auth-map-node-folder auth-map-node-top-left">
            <span className="auth-map-folder-icon">▤</span><span><strong>Mechanika</strong><small>6 zadań · 2 otwarte</small></span><i />
          </div>
          <div className="auth-map-node auth-map-node-folder auth-map-node-top-right">
            <span className="auth-map-folder-icon is-blue">⌁</span><span><strong>Elektryka</strong><small>4 zadania · w toku</small></span><i />
          </div>
          <div className="auth-map-node auth-map-node-folder auth-map-node-bottom-left">
            <span className="auth-map-folder-icon is-amber">▧</span><span><strong>Dokumentacja</strong><small>8 plików projektu</small></span><i />
          </div>
          <div className="auth-map-node auth-map-node-folder auth-map-node-bottom-right">
            <span className="auth-map-folder-icon">✓</span><span><strong>Testy</strong><small>3 zadania · gotowe</small></span><i />
          </div>
        </div>
      </div>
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
          <label className="checkbox-line login-remember">
            <input type="checkbox" checked={rememberMe} onChange={(event) => {
              setRememberMe(event.target.checked);
              if (!event.target.checked) storeRememberedEmail(null);
            }} />
            Zapamiętaj logowanie
          </label>
          {error && <p className="form-error" role="alert">{error}</p>}
          <button className="button button-primary" disabled={pending} type="submit">
            {isEnteringApp ? "Otwieranie przestrzeni…" : pending ? "Logowanie…" : "Zaloguj się"}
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

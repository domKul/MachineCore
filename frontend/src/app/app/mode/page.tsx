"use client";

import Link from "next/link";
import { useState } from "react";
import { BrandMark } from "@/components/brand-mark";
import { apiErrorMessage, apiRequest } from "@/lib/api";

export default function ModePage() {
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);

  async function logout() {
    setPending(true);
    try {
      await apiRequest("/api/v1/auth/logout/", { method: "POST" });
      window.location.replace("/login");
    } catch (reason) {
      setError(apiErrorMessage(reason));
      setPending(false);
    }
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="brand"><BrandMark />MachineCore</div>
        <p className="eyebrow">Przestrzeń robocza</p>
        <h1>Wybierz tryb pracy</h1>
        <nav className="mode-options" aria-label="Tryb pracy">
          <Link href="/app/warehouse">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <path d="M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7.5 4.5l9 5v4" />
            </svg>
            <span>Magazyn<small>Wyszukiwanie części firmy</small></span>
          </Link>
          <Link href="/app">
            <svg viewBox="0 0 24 24" aria-hidden="true">
              <rect x="2" y="3" width="20" height="18" rx="3" />
              <path d="M2 9h20M9 9v12" />
            </svg>
            <span>Strona<small>Pełny widok MachineCore</small></span>
          </Link>
        </nav>
        {error && <p className="form-error" role="alert">{error}</p>}
        <button className="button button-quiet" disabled={pending} onClick={logout}>Wyloguj się</button>
      </section>
    </main>
  );
}

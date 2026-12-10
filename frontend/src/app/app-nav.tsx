"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";

export type AppUser = {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  is_platform_admin: boolean;
};

export function AppNav({ user }: { user: AppUser }) {
  const router = useRouter();
  const [error, setError] = useState("");

  async function signOut() {
    setError("");
    try {
      await apiRequest("/api/v1/auth/logout/", { method: "POST" });
      router.replace("/login");
      router.refresh();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  return (
    <header className="app-header">
      <Link className="brand" href="/app" aria-label="MachineCore — przestrzeń robocza">
        <span className="brand-mark" aria-hidden="true">M</span>
        <span>MachineCore</span>
      </Link>
      <nav aria-label="Nawigacja konta" className="app-nav-links">
        <Link href="/app">Firmy</Link>
        <Link href="/app/projects">Projekty</Link>
        <Link href="/app/components">Komponenty</Link>
        <Link href="/app/settings/company">Ustawienia firmy</Link>
        <Link href="/app/account">Moje konto</Link>
      </nav>
      <div className="user-menu">
        <span>{user.first_name || user.email}</span>
        <button className="button button-quiet" onClick={signOut} type="button">Wyloguj</button>
      </div>
      {error && <span className="nav-error" role="alert">{error}</span>}
    </header>
  );
}

"use client";

import { useEffect, useState, type ReactNode } from "react";
import { useRouter } from "next/navigation";

import { AppNav, type AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest } from "@/lib/api";

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<AppUser | null>(null);

  useEffect(() => {
    let active = true;
    void apiRequest<{ user: AppUser }>("/api/v1/auth/me/")
      .then(({ user: currentUser }) => {
        if (active) setUser(currentUser);
      })
      .catch((requestError) => {
        if (active && apiErrorMessage(requestError).toLowerCase().includes("zaloguj")) {
          router.replace("/login");
        }
      });
    return () => {
      active = false;
    };
  }, [router]);

  return (
    <div className="app-shell">
      {user && <AppNav user={user} />}
      {children}
    </div>
  );
}

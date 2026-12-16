"use client";

import { useEffect, useState, type ReactNode } from "react";
import { usePathname, useRouter } from "next/navigation";

import { AppNav, type AppUser } from "@/app/app-nav";
import { apiErrorMessage, apiRequest, RequestError } from "@/lib/api";
import { warehouseReturnPath } from "@/lib/warehouse-qr";
import { UpdateAuthUserContext } from "@/lib/auth-user-context";

export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [user, setUser] = useState<AppUser | null>(null);
  const [loadError, setLoadError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let active = true;
    void apiRequest<{ user: AppUser }>("/api/v1/auth/me/")
      .then(({ user: currentUser }) => {
        if (active) setUser(currentUser);
      })
      .catch((error: unknown) => {
        if (!active) return;
        if (error instanceof RequestError && ["permission_denied", "authentication_required"].includes(error.code)) {
          const next = warehouseReturnPath(window.location.pathname);
          router.replace(next ? `/login?next=${encodeURIComponent(next)}` : "/login");
        } else {
          setLoadError(apiErrorMessage(error));
        }
      });
    return () => { active = false; };
  }, [router, attempt]);

  useEffect(() => {
    if (user?.must_change_password && pathname !== "/app/account") {
      const next = warehouseReturnPath(pathname);
      router.replace(next ? `/app/account?next=${encodeURIComponent(next)}` : "/app/account");
    }
  }, [pathname, router, user?.must_change_password]);

  if (!user || (user.must_change_password && pathname !== "/app/account")) {
    if (loadError) return <main className="app-loading"><div><p role="alert">{loadError}</p><button className="button button-secondary" onClick={() => { setLoadError(""); setAttempt((value) => value + 1); }} type="button">Spróbuj ponownie</button></div></main>;
    return <main className="app-loading" role="status">Ładowanie konta…</main>;
  }

  if (pathname === "/app/mode" || pathname === "/app/warehouse" || pathname.startsWith("/app/warehouse/parts/")) return children;

  return (
    <UpdateAuthUserContext.Provider value={setUser}>
      <div className="app-shell">
        <AppNav user={user} />
        {children}
      </div>
    </UpdateAuthUserContext.Provider>
  );
}

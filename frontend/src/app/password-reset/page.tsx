import { Suspense } from "react";

import { PasswordResetForm } from "./form";

export default function PasswordResetPage() {
  return (
    <Suspense fallback={<main className="auth-page"><p>Ładowanie…</p></main>}>
      <PasswordResetForm />
    </Suspense>
  );
}

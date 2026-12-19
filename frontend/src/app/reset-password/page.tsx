import { Suspense } from "react";

import { PasswordResetForm } from "../password-reset/form";

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<main className="auth-page"><p>Ładowanie…</p></main>}>
      <PasswordResetForm />
    </Suspense>
  );
}

import { Suspense } from "react";

import { VerifyEmailAction } from "./verify-action";

export default function VerifyEmailPage() {
  return (
    <Suspense fallback={<main className="auth-page"><p>Ładowanie…</p></main>}>
      <VerifyEmailAction />
    </Suspense>
  );
}

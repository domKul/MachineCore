import { Suspense } from "react";

import { InvitationAcceptForm } from "./form";

export default function InvitationAcceptPage() {
  return (
    <Suspense fallback={<main className="auth-page"><p>Ładowanie zaproszenia…</p></main>}>
      <InvitationAcceptForm />
    </Suspense>
  );
}

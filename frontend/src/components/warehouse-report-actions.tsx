"use client";

import { useState } from "react";
import { apiErrorMessage } from "@/lib/api";

type Report = "labels" | "inventory" | "audit";
const filenames: Record<Report, string> = {
  labels: "etykiety-qr.pdf",
  inventory: "inwentaryzacja.pdf",
  audit: "audyt-magazynu.pdf",
};

export function WarehouseReportActions({ canManage }: { canManage: boolean }) {
  const [open, setOpen] = useState(false);
  const [pending, setPending] = useState<Report | null>(null);
  const [error, setError] = useState("");

  async function download(report: Report) {
    if (pending) return;
    setPending(report);
    setError("");
    try {
      const response = await fetch(`/api/v1/components/warehouse/reports/${report}/`, {
        credentials: "same-origin", cache: "no-store",
      });
      if (!response.ok) {
        const data = await response.json().catch(() => null) as { error?: { message?: string } } | null;
        throw new Error(data?.error?.message ?? "Nie udało się wygenerować raportu.");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filenames[report];
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 60_000);
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setPending(null);
    }
  }

  return <div className="warehouse-report-actions">
    <button className="button button-secondary" type="button" disabled={pending !== null} onClick={() => void download("labels")}>
      {pending === "labels" ? "Generowanie…" : "Wszystkie QR · PDF"}
    </button>
    <button className="button button-quiet" type="button" aria-expanded={open} aria-controls="warehouse-reports-panel"
      onClick={() => setOpen(value => !value)}>{canManage ? "Tryb audytowy" : "Raporty magazynu"}</button>
    {open && <section className="warehouse-reports-panel" id="warehouse-reports-panel">
      <h2>Raporty magazynu</h2>
      <p>Wybierz raport do pobrania w formacie PDF.</p>
      <div className="warehouse-report-buttons">
        {canManage && <button className="button button-secondary" type="button" disabled={pending !== null} onClick={() => void download("audit")}>
          {pending === "audit" ? "Generowanie…" : "Audyt ruchów · PDF"}
        </button>}
        <button className="button button-secondary" type="button" disabled={pending !== null} onClick={() => void download("inventory")}>
          {pending === "inventory" ? "Generowanie…" : "Inwentaryzacja · PDF"}
        </button>
      </div>
    </section>}
    {error && <p className="form-error" role="alert">{error}</p>}
  </div>;
}

"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/brand-mark";
import { WarehouseQrLabel } from "@/components/warehouse-qr-label";
import { WarehouseStockActions } from "@/components/warehouse-stock-actions";
import { apiErrorMessage, apiRequest } from "@/lib/api";
import { resolveWarehouseCompany } from "@/lib/warehouse-company";
import { warehousePartPath } from "@/lib/warehouse-qr";

type Part = {
  id: string; warehouse_number: string; stock_quantity: number; can_adjust_stock: boolean;
  name: string; manufacturer: string; part_number: string; description: string;
  supplier: string; default_unit_price: string | null; currency: string;
};

export default function WarehousePartPage() {
  const { partId } = useParams<{ partId: string }>();
  return <WarehousePartDetails key={partId} partId={partId} />;
}

function WarehousePartDetails({ partId }: { partId: string }) {
  const validId = Boolean(warehousePartPath(partId));
  const [part, setPart] = useState<Part | null>(null);
  const [error, setError] = useState("");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    if (!validId) return () => controller.abort();
    async function load() {
      const company = await resolveWarehouseCompany(controller.signal);
      if (controller.signal.aborted) return;
      if (!company) throw new Error("Wybierz aktywną firmę w trybie Strona.");
      const data = await apiRequest<Part>(`/api/v1/components/warehouse/${partId}/`, {
        signal: controller.signal,
      });
      if (!controller.signal.aborted) setPart(data);
    }
    void load().catch(reason => {
      if (!controller.signal.aborted) setError(apiErrorMessage(reason));
    });
    return () => controller.abort();
  }, [partId, attempt, validId]);

  return <main className="warehouse-view warehouse-part-page">
    <header>
      <div className="brand"><BrandMark />MachineCore</div>
      <Link className="button button-quiet" href="/app/warehouse">Wróć do magazynu</Link>
    </header>
    <p className="eyebrow">Magazyn · Szczegóły części</p>
    {error || !validId ? <>
      <h1>Nie można otworzyć części</h1>
      <p className="form-error" role="alert">{error || "Nieprawidłowy identyfikator części."}</p>
      <Link className="button button-quiet" href="/app">Wybierz firmę w trybie Strona</Link>
      {validId && <button className="button button-secondary" onClick={() => {
        setError(""); setPart(null); setAttempt(value => value + 1);
      }}>Spróbuj ponownie</button>}
    </> : !part ? <p role="status">Ładowanie części…</p> : <>
      <h1>{part.name}</h1>
      <div className="warehouse-stock-summary">
        <div><span>ID części</span><strong>{part.warehouse_number}</strong></div>
        <div><span>Stan magazynowy</span><strong>{part.stock_quantity} szt.</strong></div>
      </div>
      <WarehouseStockActions number={part.warehouse_number} quantity={part.stock_quantity}
        canAdjust={part.can_adjust_stock} onChange={quantity => setPart(current => current ? { ...current, stock_quantity: quantity } : current)} />
      <section className="warehouse-part-info">
        <h2>Dane części</h2>
        <dl>
          <div><dt>Numer producenta</dt><dd>{part.part_number || "—"}</dd></div>
          <div><dt>Producent</dt><dd>{part.manufacturer || "—"}</dd></div>
          <div><dt>Dostawca</dt><dd>{part.supplier || "—"}</dd></div>
          <div><dt>Cena jednostkowa</dt><dd>{part.default_unit_price === null ? "—" : `${part.default_unit_price} ${part.currency}`}</dd></div>
          <div><dt>Opis</dt><dd>{part.description || "—"}</dd></div>
        </dl>
      </section>
      <WarehouseQrLabel key={part.warehouse_number} id={part.warehouse_number} name={part.name} partNumber={part.part_number} />
    </>}
  </main>;
}

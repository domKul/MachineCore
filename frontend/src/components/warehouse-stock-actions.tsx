"use client";

import { useRef, useState, type FormEvent } from "react";
import { apiErrorMessage, apiRequest, RequestError } from "@/lib/api";

type StockResult = { stock_quantity: number };

export function WarehouseStockActions({
  number, quantity, canAdjust, onChange,
}: {
  number: string;
  quantity: number;
  canAdjust: boolean;
  onChange: (quantity: number) => void;
}) {
  const [mode, setMode] = useState<"add" | "remove" | null>(null);
  const [amount, setAmount] = useState("1");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const operation = useRef<{ key: string; id: string } | null>(null);

  function choose(next: "add" | "remove") {
    if (mode === next) return;
    setMode(next);
    setError("");
    setNotice("");
    operation.current = null;
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!mode || pending) return;
    setError("");
    setNotice("");
    const count = Number(amount);
    if (!/^[1-9][0-9]*$/.test(amount) || !Number.isSafeInteger(count) || count > 2147483647) {
      setError("Podaj całkowitą liczbę sztuk większą od zera.");
      return;
    }
    if (mode === "remove" && count > quantity) {
      setError("Nie można odjąć więcej sztuk niż jest na stanie.");
      return;
    }
    const delta = mode === "add" ? count : -count;
    const key = String(delta);
    if (!operation.current || operation.current.key !== key) {
      operation.current = { key, id: crypto.randomUUID() };
    }
    setPending(true);
    try {
      const result = await apiRequest<StockResult>(`/api/v1/components/warehouse/${number}/stock/`, {
        method: "POST",
        body: JSON.stringify({ delta, request_id: operation.current.id }),
      });
      onChange(result.stock_quantity);
      operation.current = null;
      setNotice(mode === "add" ? "Dodano sztuki do stanu." : "Odjęto sztuki ze stanu.");
      setMode(null);
      setAmount("1");
    } catch (reason) {
      const details = reason instanceof RequestError ? reason.fields.delta : null;
      setError(Array.isArray(details) ? String(details[0]) : apiErrorMessage(reason));
    } finally {
      setPending(false);
    }
  }

  return <section className="warehouse-stock-actions">
    <h2>Zmiana stanu</h2>
    {!canAdjust ? <p>Zmiana stanu wymaga uprawnień administratora firmy.</p> : <>
      <div className="warehouse-stock-choices">
        <button type="button" className={`warehouse-choice ${mode === "add" ? "is-selected" : ""}`} disabled={pending} onClick={() => choose("add")}>
          <span aria-hidden="true">+</span> Dodaj sztuki
        </button>
        <button type="button" className={`warehouse-choice ${mode === "remove" ? "is-selected" : ""}`} disabled={pending} onClick={() => choose("remove")}>
          <span aria-hidden="true">−</span> Odejmij sztuki
        </button>
      </div>
      {mode && <form className="warehouse-stock-form" onSubmit={submit}>
        <label htmlFor="stock-amount">Liczba sztuk do {mode === "add" ? "dodania" : "odjęcia"}</label>
        <input id="stock-amount" type="number" inputMode="numeric" min="1" max="2147483647" step="1"
          value={amount} disabled={pending} required onChange={event => {
            setAmount(event.target.value);
            setError("");
            operation.current = null;
          }} />
        <button className="button button-primary" disabled={pending} type="submit">
          {pending ? "Zapisywanie…" : mode === "add" ? "Potwierdź dodanie" : "Potwierdź odjęcie"}
        </button>
      </form>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="notice" role="status">{notice}</p>}
    </>}
  </section>;
}

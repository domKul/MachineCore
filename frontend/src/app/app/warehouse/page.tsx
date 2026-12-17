"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { WarehouseQrScanner } from "@/components/warehouse-qr-scanner";
import { warehousePartPath } from "@/lib/warehouse-qr";
import { useEffect, useState } from "react";
import { BrandMark } from "@/components/brand-mark";
import { apiErrorMessage, apiRequest } from "@/lib/api";

type Part = { id: string; warehouse_number: string; stock_quantity: number; name: string; manufacturer: string; part_number: string; description: string };
type Results = { components: Part[]; next_offset: number | null };
type Companies = { active_organization_id: string | null; organizations: { id: string; name: string }[] };
const limit = 10;

export default function WarehousePage() {
  const router = useRouter();
  const [scanning, setScanning] = useState(false);
  const [query, setQuery] = useState("");
  const [offset, setOffset] = useState(0);
  const [results, setResults] = useState<Results | null>(null);
  const [company, setCompany] = useState("");
  const [error, setError] = useState("");
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    const mobilePointer = window.matchMedia("(pointer: coarse)");
    function handlePointerChange(event: MediaQueryListEvent) {
      if (!event.matches) setScanning(false);
    }
    mobilePointer.addEventListener("change", handlePointerChange);
    return () => mobilePointer.removeEventListener("change", handlePointerChange);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    apiRequest<Companies>("/api/v1/organizations/", { signal }).then((data) => {
      if (signal.aborted) return;
      const active = data.organizations.find(item => item.id === data.active_organization_id);
      if (active) setCompany(active.name);
      else setError("Wybierz aktywną firmę w trybie Strona.");
    }).catch(reason => {
      if (!signal.aborted) setError(apiErrorMessage(reason));
    });
    return () => controller.abort();
  }, [retry]);

  useEffect(() => {
    if (!company) return;
    const controller = new AbortController();
    const { signal } = controller;
    const timer = window.setTimeout(async () => {
      try {
        const params = new URLSearchParams({ q: query.trim(), limit: String(limit), offset: String(offset), include_archived: "false" });
        const data = await apiRequest<Results>(`/api/v1/components/?${params}`, { signal });
        if (!signal.aborted) setResults(data);
      } catch (reason) {
        if (!signal.aborted) setError(apiErrorMessage(reason));
      }
    }, 250);
    return () => { window.clearTimeout(timer); controller.abort(); };
  }, [company, query, offset, retry]);

  function search(value: string, start = 0) {
    setQuery(value);
    setOffset(start);
    setResults(null);
    setError("");
  }

  return (
    <main className="warehouse-view">
      <header>
        <div className="brand"><BrandMark />MachineCore</div>
        <Link className="button button-quiet" href="/app/mode">Zmień tryb</Link>
      </header>
      <p className="eyebrow">{company}</p>
      <h1>Magazyn</h1>
      <div className="warehouse-scan-control">
        {!scanning && <button className="button button-secondary" type="button" onClick={() => setScanning(true)}>Skanuj kod QR</button>}
        {scanning && <WarehouseQrScanner onClose={() => setScanning(false)} onOpen={path => { setScanning(false); router.push(path); }} />}
      </div>
      <div className="form-stack">
        <label htmlFor="part-search">Szukaj części</label>
        <input id="part-search" type="search" disabled={!company} placeholder="Nazwa lub numer części" value={query} onChange={event => search(event.target.value)} />
        {error ? <>
          <p role="alert" className="form-error">{error}</p>
          <button className="button button-secondary" onClick={() => { search(query); setRetry(retry + 1); }}>Spróbuj ponownie</button>
        </> : !results ? <p role="status">Ładowanie…</p> : <>
          {!results.components.length && <p role="status">Brak części do wyświetlenia.</p>}
          {results.components.map(part => (
            <details key={part.id}>
              <summary>{part.name}<small>ID {part.warehouse_number} · {part.stock_quantity} szt.</small><small>{[part.manufacturer, part.part_number].filter(Boolean).join(" · ")}</small></summary>
              <p>{part.description}</p>
              <small>ID części · {part.warehouse_number}</small>
              <p>Stan: <strong>{part.stock_quantity} szt.</strong></p>
              <Link className="button button-secondary" href={warehousePartPath(part.warehouse_number) ?? "/app/warehouse"}>Szczegóły i etykieta QR</Link>
            </details>
          ))}
          {offset > 0 && <button className="button button-quiet" onClick={() => search(query, offset - limit)}>Poprzednie</button>}
          {results.next_offset !== null && <button className="button button-secondary" onClick={() => search(query, results.next_offset!)}>Następne</button>}
        </>}
      </div>
    </main>
  );
}

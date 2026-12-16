"use client";

import { useEffect, useRef, useState } from "react";
import { warehousePartPath } from "@/lib/warehouse-qr";

export function WarehouseQrLabel({ id, name, partNumber }: { id: string; name: string; partNumber: string }) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [generated, setGenerated] = useState(false);
  const [ready, setReady] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!generated) return;
    let cancelled = false;
    async function render() {
      try {
        const path = warehousePartPath(id);
        const canvas = canvasRef.current;
        if (!path || !canvas) throw new Error("Invalid part");
        const QRCode = await import("qrcode");
        if (cancelled) return;
        await QRCode.toCanvas(canvas, window.location.origin + path, { width: 280, margin: 3, errorCorrectionLevel: "M" });
        if (!cancelled) setReady(true);
      } catch {
        if (!cancelled) setError("Nie udało się wygenerować kodu QR. Spróbuj ponownie.");
      }
    }
    void render();
    return () => { cancelled = true; };
  }, [generated, id]);

  return <section className="warehouse-label-section">
    <h2>Etykieta na regał</h2>
    {!generated && <button className="button button-secondary" type="button" onClick={() => setGenerated(true)}>Generuj kod QR</button>}
    {generated && <>
      <div className="warehouse-print-label">
        <canvas ref={canvasRef} aria-label={`Kod QR części ${name}`} role="img" />
        <strong>{name}</strong>
        {partNumber && <span>{partNumber}</span>}
        <small>ID · {id}</small>
      </div>
      {error && <p role="alert" className="form-error">{error}</p>}
      <div className="warehouse-label-actions">
        <button className="button button-primary" type="button" disabled={!ready} onClick={() => window.print()}>Drukuj etykietę</button>
        {error && <button className="button button-quiet" type="button" onClick={() => { setGenerated(false); }}>Spróbuj ponownie</button>}
      </div>
    </>}
  </section>;
}

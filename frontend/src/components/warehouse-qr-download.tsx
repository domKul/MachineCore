"use client";

import { useState } from "react";
import { apiErrorMessage } from "@/lib/api";
import { warehousePartPath } from "@/lib/warehouse-qr";

export function WarehouseQrDownload({ number, name }: { number: string; name: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");

  async function download() {
    const path = warehousePartPath(number);
    if (!path || pending) return;
    setPending(true);
    setError("");
    try {
      const qr = await import("qrcode");
      const data = await qr.toDataURL(window.location.origin + path, {
        width: 1024, margin: 4, errorCorrectionLevel: "M",
      });
      const link = document.createElement("a");
      link.href = data;
      const filename = Array.from(name.trim(), character =>
        character.charCodeAt(0) < 32 || '<>:"/\\|?*'.includes(character) ? "_" : character
      ).join("");
      link.download = `${filename || number}.png`;
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (reason) {
      setError(apiErrorMessage(reason));
    } finally {
      setPending(false);
    }
  }

  return <div className="catalog-qr-download">
    <button className="button button-secondary" type="button" disabled={pending} onClick={() => void download()}>
      {pending ? "Generowanie…" : "Pobierz QR"}
    </button>
    {error && <small role="alert" className="form-error">{error}</small>}
  </div>;
}

"use client";

import { useEffect, useRef, useState } from "react";
import type { IScannerControls } from "@zxing/browser";
import { scannedPartPath } from "@/lib/warehouse-qr";

export function WarehouseQrScanner({ onOpen, onClose }: { onOpen: (path: string) => void; onClose: () => void }) {
  const videoRef = useRef<HTMLVideoElement>(null);
  const onOpenRef = useRef(onOpen);
  const [error, setError] = useState("");
  useEffect(() => { onOpenRef.current = onOpen; }, [onOpen]);

  useEffect(() => {
    let cancelled = false;
    let controls: IScannerControls | undefined;
    let found = false;
    const video = videoRef.current;
    async function start() {
      if (!video || !navigator.mediaDevices?.getUserMedia) {
        setError("Aparat wymaga bezpiecznego połączenia HTTPS i obsługiwanej przeglądarki.");
        return;
      }
      try {
        const { BrowserQRCodeReader } = await import("@zxing/browser");
        if (cancelled) return;
        const reader = new BrowserQRCodeReader();
        const scanner = await reader.decodeFromConstraints(
          { audio: false, video: { facingMode: { ideal: "environment" } } },
          video,
          (result, _error, callbackControls) => {
            if (!result || cancelled || found) return;
            const path = scannedPartPath(result.getText(), window.location.origin);
            if (!path) {
              setError("Ten kod nie wskazuje części w tej aplikacji. Zeskanuj właściwą etykietę.");
              return;
            }
            found = true;
            callbackControls.stop();
            onOpenRef.current(path);
          },
        );
        controls = scanner;
        if (cancelled || found) scanner.stop();
      } catch {
        if (!cancelled) setError("Nie udało się uruchomić aparatu. Sprawdź uprawnienia przeglądarki.");
      }
    }
    void start();
    return () => {
      cancelled = true;
      controls?.stop();
      const stream = video?.srcObject;
      if (stream instanceof MediaStream) stream.getTracks().forEach(track => track.stop());
      if (video) video.srcObject = null;
    };
  }, []);

  return <section className="warehouse-scanner" aria-label="Skaner QR">
    <h2>Skanuj etykietę QR</h2>
    <p>Skieruj aparat na kod części.</p>
    <div className="warehouse-camera-frame">
      <video ref={videoRef} autoPlay muted playsInline />
      <span className="warehouse-camera-guide" aria-hidden="true" />
    </div>
    {error && <p className="form-error" role="alert">{error}</p>}
    <button className="button button-quiet" type="button" onClick={onClose}>Zamknij skaner</button>
  </section>;
}

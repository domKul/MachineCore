import Link from "next/link";

import { BrandMark } from "@/components/brand-mark";

function MachineScene() {
  return (
    <div className="landing-visual" aria-label="Animowana ilustracja przemysłowej linii produkcyjnej" role="img">
      <div className="landing-visual-glow" />
      <svg className="machine-scene-svg" viewBox="0 0 640 520" aria-hidden="true">
        <defs>
          <linearGradient id="machine-core" x1="0" x2="1" y1="0" y2="1">
            <stop offset="0" stopColor="#172c3a" />
            <stop offset="1" stopColor="#101a25" />
          </linearGradient>
          <radialGradient id="machine-halo">
            <stop offset="0" stopColor="#31b998" stopOpacity=".23" />
            <stop offset="1" stopColor="#31b998" stopOpacity="0" />
          </radialGradient>
          <pattern id="scene-grid" width="28" height="28" patternUnits="userSpaceOnUse">
            <path d="M 28 0 L 0 0 0 28" fill="none" stroke="#3b5565" strokeOpacity=".25" strokeWidth="1" />
          </pattern>
        </defs>
        <circle cx="320" cy="258" r="236" fill="url(#machine-halo)" />
        <circle className="scene-orbit scene-orbit-outer" cx="320" cy="258" r="206" />
        <circle className="scene-orbit scene-orbit-mid" cx="320" cy="258" r="160" />
        <circle className="scene-orbit scene-orbit-inner" cx="320" cy="258" r="115" />
        <path className="scene-link scene-link-green" d="M320 52v66M526 258h-66M320 464v-66M114 258h66" />
        <path className="scene-link scene-link-blue" d="m174 112 47 47m245-47-47 47m0 198 47 47m-292 0 47-47" />
        <g className="scene-rotor" transform="translate(320 258)">
          <circle r="91" fill="none" stroke="#6ca9ca" strokeOpacity=".32" strokeWidth="1" strokeDasharray="4 8" />
          <path d="M0-102v18M0 84v18M-102 0h18M84 0h18M-72-72l13 13m118 118 13 13m0-144-13 13M-59 59l-13 13" stroke="#74d4b0" strokeLinecap="round" strokeWidth="3" />
        </g>
        <rect x="196" y="150" width="248" height="216" rx="25" fill="url(#machine-core)" stroke="#40596a" strokeWidth="1.5" />
        <rect x="210" y="164" width="220" height="188" rx="17" fill="url(#scene-grid)" />
        <path d="M235 286h34v-34h35v34h35v-63h36v63h28" fill="none" stroke="#6ecfaa" strokeLinecap="round" strokeLinejoin="round" strokeWidth="4" />
        <path d="M241 306h155M241 320h94" fill="none" stroke="#5d7890" strokeLinecap="round" strokeWidth="5" />
        <circle cx="386" cy="320" r="5" fill="#81aaff" />
        <circle cx="320" cy="218" r="11" fill="#172a38" stroke="#7fe0b8" strokeWidth="2" />
        <circle cx="320" cy="218" r="3" fill="#7fe0b8" />
        <g className="scene-node scene-node-top"><circle cx="320" cy="52" r="13" /><path d="M315 52h10m-5-5v10" /></g>
        <g className="scene-node scene-node-right"><circle cx="526" cy="258" r="13" /><path d="M521 258h10m-5-5v10" /></g>
        <g className="scene-node scene-node-bottom"><circle cx="320" cy="464" r="13" /><path d="M315 464h10m-5-5v10" /></g>
        <g className="scene-node scene-node-left"><circle cx="114" cy="258" r="13" /><path d="M109 258h10m-5-5v10" /></g>
      </svg>
      <div className="hero-data-chip hero-chip-top"><span className="chip-pulse" />LINIA PRODUKCYJNA <strong>W PRACY</strong></div>
      <div className="hero-data-chip hero-chip-left"><span className="chip-icon">↗</span><span>Projekt 04<strong>72% gotowości</strong></span></div>
      <div className="hero-data-chip hero-chip-right"><span className="chip-icon chip-icon-blue">⚙</span><span>Komponenty<strong>18 pozycji</strong></span></div>
      <div className="hero-data-chip hero-chip-bottom"><span className="chip-icon chip-icon-green">✓</span><span>Przegląd techniczny<strong>Zaplanowany · 14:30</strong></span></div>
    </div>
  );
}

export default function HomePage() {
  return (
    <main className="landing-page">
      <header className="landing-header">
        <Link className="landing-brand" href="/" aria-label="MachineCore — strona główna">
          <BrandMark className="landing-brand-mark" />
          <span>Machine<span>Core</span></span>
        </Link>
        <nav aria-label="Nawigacja strony głównej" className="landing-nav">
          <a href="#mozliwosci">Możliwości</a>
          <a href="#przeplyw">Jak działa</a>
        </nav>
        <Link className="landing-login-link" href="/login">Zaloguj się</Link>
      </header>

      <section className="landing-hero">
        <div className="landing-copy">
          <p className="landing-eyebrow"><span /> SYSTEM ZARZĄDZANIA PROJEKTAMI TECHNICZNYMI</p>
          <h1>Każdy projekt.<br /><span>Każda maszyna.</span><br />Pełna kontrola.</h1>
          <p className="landing-lede">Połącz zadania, komponenty, dokumentację i postęp prac w jednej przestrzeni stworzonej dla zespołów technicznych.</p>
          <div className="landing-actions">
            <Link className="landing-primary-cta" href="/login">Otwórz przestrzeń <span aria-hidden="true">↗</span></Link>
            <a className="landing-secondary-cta" href="#mozliwosci"><span aria-hidden="true">↓</span> Zobacz możliwości</a>
          </div>
          <div className="landing-proof"><span className="landing-proof-dot" /> Wspólna mapa projektu <i /> Katalog komponentów <i /> Dokumentacja w jednym miejscu</div>
        </div>
        <MachineScene />
        <div className="landing-scroll-cue"><span /> Przewiń, aby poznać MachineCore</div>
      </section>

      <section className="landing-capabilities" id="mozliwosci">
        <div className="landing-section-heading">
          <p className="landing-eyebrow"><span /> JEDNO MIEJSCE DLA ZESPOŁU</p>
          <h2>Od pierwszego szkicu do gotowej linii.</h2>
          <p>Zobacz stan prac, zanim pojawi się przestój. Każdy element projektu pozostaje blisko zespołu.</p>
        </div>
        <div className="landing-capability-grid">
          <article className="landing-capability-card capability-map" id="przeplyw">
            <div className="capability-card-icon">⌘</div>
            <p className="capability-index">01 / WIDOK PROJEKTU</p>
            <h3>Mapa, która pokazuje zależności.</h3>
            <p>Foldery, zadania i postęp projektu w jednym widoku, który możesz układać pod swój sposób pracy.</p>
            <div className="mini-map-graphic" aria-hidden="true"><span className="mini-map-project">PROJEKT</span><span className="mini-map-node node-a">Plan</span><span className="mini-map-node node-b">Mechanika</span><span className="mini-map-node node-c">Testy</span><i /><i /><i /></div>
          </article>
          <article className="landing-capability-card">
            <div className="capability-card-icon icon-blue">◈</div>
            <p className="capability-index">02 / KOMPONENTY</p>
            <h3>Koszty bez zgadywania.</h3>
            <p>Wspólny katalog części i ceny przypisane do konkretnego projektu, z zachowaną historią zmian.</p>
            <div className="capability-data-row"><span>Serwonapęd · AC-42</span><strong>2 480 zł</strong></div>
            <div className="capability-data-row"><span>Czujnik zbliżeniowy · PNP</span><strong>340 zł</strong></div>
          </article>
          <article className="landing-capability-card">
            <div className="capability-card-icon icon-amber">▤</div>
            <p className="capability-index">03 / DOKUMENTACJA</p>
            <h3>Dokumenty przy pracy.</h3>
            <p>Pliki, notatki i linki pozostają w kontekście folderu, którego dotyczą.</p>
            <div className="capability-file-row"><span>PDF</span> Schemat-elektryczny.pdf <small>2.4 MB</small></div>
            <div className="capability-file-row"><span>STEP</span> Uchwyt-silnika.step <small>840 KB</small></div>
          </article>
        </div>
      </section>

      <footer className="landing-footer">
        <Link className="landing-brand" href="/" aria-label="MachineCore — strona główna"><BrandMark className="landing-brand-mark" /><span>Machine<span>Core</span></span></Link>
        <span>Przestrzeń robocza dla inżynierii.</span>
        <Link href="/login">Przejdź do aplikacji <span aria-hidden="true">↗</span></Link>
      </footer>
    </main>
  );
}

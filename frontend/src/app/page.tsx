import Link from "next/link";

export default function Home() {
  return (
    <main className="shell">
      <header className="topbar">
        <Link className="brand" href="/" aria-label="MachineCore — strona główna">
          <span className="brand-mark" aria-hidden="true">M</span>
          <span>MachineCore</span>
        </Link>
        <span className="environment">Środowisko deweloperskie</span>
      </header>

      <section className="welcome" aria-labelledby="welcome-title">
        <p className="eyebrow">Fundament techniczny</p>
        <h1 id="welcome-title">Witamy w MachineCore</h1>
        <p className="intro">
          Szkielet aplikacji jest gotowy. Kolejne etapy dodadzą bezpieczne organizacje,
          projekty i narzędzia inżynierskie.
        </p>
        <div className="status-card" role="status">
          <span className="status-dot" aria-hidden="true" />
          <div>
            <strong>Interfejs działa</strong>
            <p>Polska lokalizacja · Europe/Warsaw · PLN</p>
          </div>
        </div>
      </section>

      <footer>MachineCore · platforma dla projektów inżynierskich</footer>
    </main>
  );
}

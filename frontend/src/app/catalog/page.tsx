"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest, ApiError } from "@/lib/api";

type Organization = { id: string; is_current: boolean; name: string };
type Session = { organizations: Organization[] };
type CatalogItem = { id: string; name: string; description: string; manufacturer_name: string; manufacturer_part_number: string; category_name: string; unit_symbol: string; technical_parameters: Record<string, unknown>; product_url: string; private_notes: string; document_links: { title: string; url: string }[] };
type SharedItem = { id: string; name: string; manufacturer: { name: string }; manufacturer_part_number: string; category: { name: string }; unit: { symbol: string }; technical_parameters: Record<string, unknown> };
type CatalogResponse = { components: CatalogItem[]; shared_components: SharedItem[] };

export default function CatalogPage() {
  const router = useRouter();
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [items, setItems] = useState<CatalogResponse>({ components: [], shared_components: [] });
  const [error, setError] = useState("");
  const [name, setName] = useState("");
  const [manufacturer, setManufacturer] = useState("");
  const [mpn, setMpn] = useState("");
  const [category, setCategory] = useState("");
  const [unit, setUnit] = useState("szt.");
  const [parameters, setParameters] = useState("{}");
  const load = useCallback(async () => {
    try {
      const session = await apiRequest<Session>("/api/v1/auth/session/");
      const active = session.organizations.find((org) => org.is_current) ?? null;
      if (!active) { setOrganization(null); return; }
      setOrganization(active);
      setItems(await apiRequest<CatalogResponse>(`/api/v1/organizations/${active.id}/catalog/`));
    } catch (caught) {
      if (caught instanceof ApiError && [401, 403].includes(caught.status)) { router.replace("/login"); return; }
      setError(caught instanceof Error ? caught.message : "Nie udało się pobrać katalogu.");
    }
  }, [router]);
  useEffect(() => { void load(); }, [load]);

  async function createComponent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organization) return;
    try {
      const technical_parameters = JSON.parse(parameters) as Record<string, unknown>;
      await apiRequest(`/api/v1/organizations/${organization.id}/catalog/`, { method: "POST", body: JSON.stringify({ name, manufacturer_name: manufacturer, manufacturer_part_number: mpn, category_name: category, unit_symbol: unit, technical_parameters }) });
      setName(""); setManufacturer(""); setMpn(""); setCategory(""); setParameters("{}"); setError("");
      await load();
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Sprawdź dane komponentu i parametry JSON."); }
  }

  return <main className="app-shell"><header className="topbar"><Link className="brand" href="/"><span className="brand-mark">M</span><span>MachineCore</span></Link><Link className="button button-quiet" href="/">Powrót do przestrzeni</Link></header><div className="workspace" style={{ maxWidth: 1180, margin: "0 auto", padding: "32px 24px" }}>
    <div className="page-heading"><div><p className="eyebrow">{organization?.name ?? "Organizacja"}</p><h1>Katalog komponentów</h1><p className="intro">Wspólne dane referencyjne i prywatne pozycje organizacji.</p></div><span className="locale-chip">{items.components.length + items.shared_components.length} pozycji</span></div>
    {error && <p className="notice notice-error" role="alert">{error}</p>}
    <section className="panel"><div className="panel-heading"><div><p className="eyebrow">Katalog organizacji</p><h2>Dodaj komponent</h2></div></div><form className="project-create-form" onSubmit={createComponent}>
      <label>Nazwa<input required maxLength={200} value={name} onChange={(e) => setName(e.target.value)} /></label><label>Producent<input maxLength={160} value={manufacturer} onChange={(e) => setManufacturer(e.target.value)} /></label><label>MPN<input maxLength={120} value={mpn} onChange={(e) => setMpn(e.target.value)} /></label><label>Kategoria<input maxLength={120} value={category} onChange={(e) => setCategory(e.target.value)} /></label><label>Jednostka<input maxLength={32} value={unit} onChange={(e) => setUnit(e.target.value)} /></label><label>Parametry techniczne (JSON)<input value={parameters} onChange={(e) => setParameters(e.target.value)} /></label><button className="button button-primary" type="submit">Zapisz komponent</button>
    </form></section>
    <section className="panel"><div className="panel-heading"><div><p className="eyebrow">Prywatne pozycje</p><h2>Komponenty organizacji</h2></div></div><div className="table-wrap"><table><thead><tr><th>Nazwa</th><th>Producent / MPN</th><th>Kategoria</th><th>Jednostka</th><th>Parametry</th></tr></thead><tbody>{items.components.map((item) => <tr key={item.id}><td><strong>{item.name}</strong><small>{item.description}</small></td><td>{item.manufacturer_name || "—"}<small>{item.manufacturer_part_number}</small></td><td>{item.category_name || "—"}</td><td>{item.unit_symbol || "—"}</td><td><code>{JSON.stringify(item.technical_parameters)}</code></td></tr>)}{items.components.length === 0 && <tr><td colSpan={5}>Brak prywatnych komponentów.</td></tr>}</tbody></table></div></section>
    <section className="panel"><div className="panel-heading"><div><p className="eyebrow">Dane współdzielone</p><h2>Komponenty referencyjne</h2></div></div><div className="table-wrap"><table><thead><tr><th>Nazwa</th><th>Producent / MPN</th><th>Kategoria</th><th>Jednostka</th></tr></thead><tbody>{items.shared_components.map((item) => <tr key={item.id}><td>{item.name}</td><td>{item.manufacturer.name}<small>{item.manufacturer_part_number}</small></td><td>{item.category.name}</td><td>{item.unit.symbol}</td></tr>)}{items.shared_components.length === 0 && <tr><td colSpan={4}>Katalog referencyjny nie zawiera jeszcze pozycji.</td></tr>}</tbody></table></div></section>
  </div></main>;
}

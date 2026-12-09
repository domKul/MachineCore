"use client";

import Link from "next/link";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { apiRequest, ApiError } from "@/lib/api";

type Organization = { id: string; is_current: boolean; name: string; role: string };
type Session = { organizations: Organization[] };
type Manufacturer = { id: string; name: string; website_url: string };
type Category = { id: string; name: string };
type Unit = { id: string; symbol: string; name: string };
type DocumentLink = { title: string; url: string };
type CatalogItem = {
  id: string; reference_component: string | null; name: string; description: string;
  manufacturer_name: string; manufacturer_part_number: string; category_name: string; unit_symbol: string;
  technical_parameters: Record<string, unknown>; product_url: string; private_notes: string;
  document_links: DocumentLink[];
};
type SharedItem = {
  id: string; name: string; description: string; manufacturer: Manufacturer;
  manufacturer_part_number: string; category: Category; unit: Unit;
  technical_parameters: Record<string, unknown>; product_url: string;
};
type CatalogResponse = {
  manufacturers: Manufacturer[]; categories: Category[]; units: Unit[];
  components: CatalogItem[]; shared_components: SharedItem[];
};
type FormValues = {
  name: string; description: string; manufacturer_name: string; manufacturer_part_number: string;
  category_name: string; unit_symbol: string; technical_parameters: string; product_url: string;
  private_notes: string; document_links: string; reference_component: string;
};

const emptyForm: FormValues = {
  name: "", description: "", manufacturer_name: "", manufacturer_part_number: "",
  category_name: "", unit_symbol: "szt.", technical_parameters: "{}", product_url: "",
  private_notes: "", document_links: "[]", reference_component: "",
};

function fromItem(item: CatalogItem): FormValues {
  return {
    name: item.name, description: item.description, manufacturer_name: item.manufacturer_name,
    manufacturer_part_number: item.manufacturer_part_number, category_name: item.category_name,
    unit_symbol: item.unit_symbol, technical_parameters: JSON.stringify(item.technical_parameters, null, 2),
    product_url: item.product_url, private_notes: item.private_notes,
    document_links: JSON.stringify(item.document_links, null, 2), reference_component: item.reference_component ?? "",
  };
}

export default function CatalogPage() {
  const router = useRouter();
  const [organization, setOrganization] = useState<Organization | null>(null);
  const [items, setItems] = useState<CatalogResponse>({ manufacturers: [], categories: [], units: [], components: [], shared_components: [] });
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [form, setForm] = useState<FormValues>(emptyForm);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const load = useCallback(async (search = "") => {
    try {
      const session = await apiRequest<Session>("/api/v1/auth/session/");
      const active = session.organizations.find((org) => org.is_current) ?? null;
      if (!active) { setOrganization(null); return; }
      setOrganization(active);
      const suffix = search.trim() ? `?q=${encodeURIComponent(search.trim())}` : "";
      setItems(await apiRequest<CatalogResponse>(`/api/v1/organizations/${active.id}/catalog/${suffix}`));
      setError("");
    } catch (caught) {
      if (caught instanceof ApiError && [401, 403].includes(caught.status)) { router.replace("/login"); return; }
      setError(caught instanceof Error ? caught.message : "Nie udało się pobrać katalogu.");
    }
  }, [router]);

  useEffect(() => {
    const timer = window.setTimeout(() => { void load(); }, 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  function setField<K extends keyof FormValues>(key: K, value: FormValues[K]) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  function chooseReference(id: string) {
    const shared = items.shared_components.find((component) => component.id === id);
    if (!shared) { setField("reference_component", ""); return; }
    setForm((current) => ({
      ...current,
      reference_component: id,
      name: shared.name,
      description: shared.description,
      manufacturer_name: shared.manufacturer.name,
      manufacturer_part_number: shared.manufacturer_part_number,
      category_name: shared.category.name,
      unit_symbol: shared.unit.symbol,
      technical_parameters: JSON.stringify(shared.technical_parameters, null, 2),
      product_url: shared.product_url,
    }));
  }

  function beginEdit(item: CatalogItem) {
    setEditingId(item.id);
    setForm(fromItem(item));
    setError("");
    setNotice("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function resetForm() {
    setEditingId(null);
    setForm(emptyForm);
  }

  async function saveComponent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!organization) return;
    setSaving(true);
    setError("");
    setNotice("");
    try {
      const payload = {
        ...form,
        reference_component: form.reference_component || null,
        technical_parameters: JSON.parse(form.technical_parameters) as Record<string, unknown>,
        document_links: JSON.parse(form.document_links) as DocumentLink[],
      };
      const url = `/api/v1/organizations/${organization.id}/catalog/${editingId ? `${editingId}/` : ""}`;
      await apiRequest<CatalogItem>(url, { method: editingId ? "PATCH" : "POST", body: JSON.stringify(payload) });
      setNotice(editingId ? "Zapisano zmiany komponentu." : "Dodano komponent do katalogu organizacji.");
      resetForm();
      await load(query);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Sprawdź parametry JSON i linki do dokumentacji.");
    } finally { setSaving(false); }
  }

  async function archive(item: CatalogItem) {
    if (!organization || !window.confirm(`Zarchiwizować komponent „${item.name}”?`)) return;
    setError("");
    setNotice("");
    try {
      await apiRequest(`/api/v1/organizations/${organization.id}/catalog/${item.id}/archive/`, { method: "POST", body: "{}" });
      setNotice(`Zarchiwizowano: ${item.name}.`);
      if (editingId === item.id) resetForm();
      await load(query);
    } catch (caught) { setError(caught instanceof Error ? caught.message : "Nie udało się zarchiwizować komponentu."); }
  }

  async function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await load(query);
  }

  const canEdit = Boolean(organization && ["owner", "admin", "project_manager", "engineer", "procurement"].includes(organization.role));

  return <main className="app-shell">
    <header className="topbar">
      <Link className="brand" href="/" aria-label="MachineCore — strona główna"><span className="brand-mark" aria-hidden="true">M</span><span>MachineCore</span></Link>
      <Link className="button button-quiet" href="/">Powrót do przestrzeni</Link>
    </header>
    <div className="workspace" style={{ maxWidth: 1180, margin: "0 auto", padding: "32px 24px" }}>
      <div className="page-heading">
        <div><p className="eyebrow">{organization?.name ?? "Organizacja"}</p><h1>Katalog komponentów</h1><p className="intro">Wyszukuj wspólne dane referencyjne i zarządzaj prywatnymi pozycjami organizacji.</p></div>
        <span className="locale-chip">{items.components.length + items.shared_components.length} pozycji</span>
      </div>
      {error && <p className="notice notice-error" role="alert">{error}</p>}
      {notice && <p className="notice notice-success" role="status">{notice}</p>}

      <form className="inline-form" onSubmit={search} role="search">
        <label>Szukaj komponentu<input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Nazwa, producent, MPN lub kategoria" /></label>
        <button className="button button-primary" type="submit">Szukaj</button>
        {query && <button className="button button-quiet" type="button" onClick={() => { setQuery(""); void load(""); }}>Wyczyść</button>}
      </form>

      {canEdit && <section className="panel" aria-labelledby="component-form-title">
        <div className="panel-heading"><div><p className="eyebrow">Katalog organizacji</p><h2 id="component-form-title">{editingId ? "Edytuj komponent" : "Dodaj komponent"}</h2></div></div>
        <form className="project-create-form" onSubmit={saveComponent}>
          <label>Wpis referencyjny<select value={form.reference_component} onChange={(event) => chooseReference(event.target.value)}><option value="">Komponent prywatny</option>{items.shared_components.map((component) => <option value={component.id} key={component.id}>{component.name} · {component.manufacturer.name} {component.manufacturer_part_number}</option>)}</select></label>
          <label>Nazwa<input required maxLength={200} value={form.name} onChange={(event) => setField("name", event.target.value)} /></label>
          <label>Producent<input list="catalog-manufacturers" maxLength={160} value={form.manufacturer_name} onChange={(event) => setField("manufacturer_name", event.target.value)} /></label>
          <label>MPN<input maxLength={120} value={form.manufacturer_part_number} onChange={(event) => setField("manufacturer_part_number", event.target.value)} /></label>
          <label>Kategoria<input list="catalog-categories" maxLength={120} value={form.category_name} onChange={(event) => setField("category_name", event.target.value)} /></label>
          <label>Jednostka<input list="catalog-units" maxLength={32} value={form.unit_symbol} onChange={(event) => setField("unit_symbol", event.target.value)} /></label>
          <label>Adres produktu<input type="url" maxLength={500} value={form.product_url} onChange={(event) => setField("product_url", event.target.value)} placeholder="https://…" /></label>
          <label className="catalog-wide-field">Opis<textarea rows={2} value={form.description} onChange={(event) => setField("description", event.target.value)} /></label>
          <label className="catalog-wide-field">Parametry techniczne (obiekt JSON)<textarea required rows={5} value={form.technical_parameters} onChange={(event) => setField("technical_parameters", event.target.value)} /></label>
          <label className="catalog-wide-field">Linki do dokumentacji (tablica JSON: title, url)<textarea required rows={4} value={form.document_links} onChange={(event) => setField("document_links", event.target.value)} /></label>
          <label className="catalog-wide-field">Notatki prywatne organizacji<textarea rows={2} value={form.private_notes} onChange={(event) => setField("private_notes", event.target.value)} /></label>
          <div className="catalog-form-actions"><button className="button button-primary" type="submit" disabled={saving}>{saving ? "Zapisywanie…" : editingId ? "Zapisz zmiany" : "Dodaj do katalogu"}</button>{editingId && <button className="button button-quiet" type="button" onClick={resetForm}>Anuluj edycję</button>}</div>
          <datalist id="catalog-manufacturers">{items.manufacturers.map((row) => <option value={row.name} key={row.id} />)}</datalist>
          <datalist id="catalog-categories">{items.categories.map((row) => <option value={row.name} key={row.id} />)}</datalist>
          <datalist id="catalog-units">{items.units.map((row) => <option value={row.symbol} key={row.id} label={row.name} />)}</datalist>
        </form>
      </section>}

      <section className="panel" aria-labelledby="private-catalog-title">
        <div className="panel-heading"><div><p className="eyebrow">Prywatne pozycje</p><h2 id="private-catalog-title">Komponenty organizacji</h2></div></div>
        <div className="table-wrap"><table><thead><tr><th>Nazwa</th><th>Producent / MPN</th><th>Kategoria / jednostka</th><th>Parametry i dokumentacja</th>{canEdit && <th>Akcje</th>}</tr></thead><tbody>
          {items.components.map((item) => <tr key={item.id}>
            <td><strong>{item.name}</strong><small>{item.description || item.private_notes}</small></td>
            <td>{item.manufacturer_name || "—"}<small>{item.manufacturer_part_number}</small></td>
            <td>{item.category_name || "—"}<small>{item.unit_symbol || "—"}</small></td>
            <td><details><summary>{Object.keys(item.technical_parameters).length} parametrów · {item.document_links.length} linków</summary><pre>{JSON.stringify(item.technical_parameters, null, 2)}</pre>{item.document_links.map((document) => <a key={`${document.title}-${document.url}`} href={document.url} target="_blank" rel="noreferrer">{document.title}</a>)}</details></td>
            {canEdit && <td><div className="row-actions"><button className="text-button" type="button" onClick={() => beginEdit(item)}>Edytuj</button><button className="text-button" type="button" onClick={() => void archive(item)}>Archiwizuj</button></div></td>}
          </tr>)}
          {items.components.length === 0 && <tr><td colSpan={canEdit ? 5 : 4}>Brak prywatnych komponentów pasujących do wyszukiwania.</td></tr>}
        </tbody></table></div>
      </section>

      <section className="panel" aria-labelledby="shared-catalog-title">
        <div className="panel-heading"><div><p className="eyebrow">Dane współdzielone</p><h2 id="shared-catalog-title">Komponenty referencyjne</h2></div></div>
        <div className="table-wrap"><table><thead><tr><th>Nazwa</th><th>Producent / MPN</th><th>Kategoria / jednostka</th><th>Parametry</th></tr></thead><tbody>
          {items.shared_components.map((item) => <tr key={item.id}><td>{item.name}<small>{item.description}</small></td><td>{item.manufacturer.name}<small>{item.manufacturer_part_number}</small></td><td>{item.category.name}<small>{item.unit.symbol}</small></td><td><details><summary>{Object.keys(item.technical_parameters).length} parametrów</summary><pre>{JSON.stringify(item.technical_parameters, null, 2)}</pre>{item.product_url && <a href={item.product_url} target="_blank" rel="noreferrer">Strona produktu</a>}</details></td></tr>)}
          {items.shared_components.length === 0 && <tr><td colSpan={4}>Katalog referencyjny nie zawiera pozycji pasujących do wyszukiwania. Dane globalne uzupełnia administrator platformy.</td></tr>}
        </tbody></table></div>
      </section>
      <p className="intro">Jednostki, ilości, oznaczenia i historyczne ceny przypisuje się osobno w projekcie. Linki do plików są metadanymi; przesyłanie plików będzie dostępne w module dokumentacji.</p>
    </div>
  </main>;
}

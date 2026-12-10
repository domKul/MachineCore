"use client";

import Link from "next/link";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { AppNav, type AppUser } from "@/app/app-nav";
import { Modal } from "@/components/modal";
import { apiErrorMessage, apiRequest } from "@/lib/api";

type Component = {
  id: string;
  name: string;
  manufacturer: string;
  part_number: string;
  description: string;
  default_unit_price: string | null;
  currency: string;
  tax_basis: "net" | "gross" | "unknown";
  supplier: string;
  product_url: string;
  photo_url: string;
  documentation_url: string;
  is_archived: boolean;
};
type History = { id: string; old_amount: string | null; new_amount: string | null; old_currency: string; new_currency: string; old_tax_basis: string; new_tax_basis: string; source: string; actor_name: string; created_at: string };
type Draft = Omit<Component, "id" | "is_archived" | "default_unit_price"> & {
  default_unit_price: string;
};

function emptyDraft(currency = "PLN"): Draft {
  return { name: "", manufacturer: "", part_number: "", description: "", default_unit_price: "", currency, tax_basis: "unknown", supplier: "", product_url: "", photo_url: "", documentation_url: "" };
}

function formatPrice(value: string | null, currency: string) {
  if (value === null) return "Cena nieznana";
  return `${value} ${currency}`;
}

export default function CatalogWorkspace() {
  const [user, setUser] = useState<AppUser | null>(null);
  const [components, setComponents] = useState<Component[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [defaultCurrency, setDefaultCurrency] = useState("PLN");
  const [draft, setDraft] = useState<Draft>(emptyDraft());
  const [editingId, setEditingId] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [includeArchived, setIncludeArchived] = useState(false);
  const [offset, setOffset] = useState(0);
  const [nextOffset, setNextOffset] = useState<number | null>(null);
  const [histories, setHistories] = useState<Record<string, History[]>>({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [pending, setPending] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);

  const load = useCallback(async () => {
    try {
      const [me, result] = await Promise.all([
        apiRequest<{ user: AppUser }>("/api/v1/auth/me/"),
        apiRequest<{ components: Component[]; can_manage_catalog: boolean; default_currency: string; next_offset: number | null }>(
          `/api/v1/components/?q=${encodeURIComponent(search)}&include_archived=${includeArchived}&limit=50&offset=${offset}`,
        ),
      ]);
      setUser(me.user);
      setComponents(result.components);
      setCanManage(result.can_manage_catalog);
      setDefaultCurrency(result.default_currency);
      setNextOffset(result.next_offset);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [includeArchived, offset, search]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  function setField<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  function beginEdit(component: Component) {
    setEditingId(component.id);
    setDraft({ ...component, default_unit_price: component.default_unit_price ?? "" });
    setEditorOpen(true);
  }

  function cancelEdit() {
    setEditingId(null);
    setDraft(emptyDraft(defaultCurrency));
    setEditorOpen(false);
  }

  async function saveComponent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    const payload = { ...draft, default_unit_price: draft.default_unit_price.trim() || null };
    try {
      if (editingId) {
        await apiRequest(`/api/v1/components/${editingId}/`, { method: "PATCH", body: JSON.stringify(payload) });
        setNotice("Zapisano zmiany komponentu.");
      } else {
        await apiRequest("/api/v1/components/", { method: "POST", body: JSON.stringify(payload) });
        setNotice("Dodano komponent do katalogu firmy.");
      }
      cancelEdit();
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    finally { setPending(false); }
  }

  async function setArchived(component: Component) {
    const archived = !component.is_archived;
    if (archived && !window.confirm(`Zarchiwizować „${component.name}”? Istniejące pozycje folderów zachowają swoje ceny.`)) return;
    try {
      await apiRequest(`/api/v1/components/${component.id}/archive/`, { method: "POST", body: JSON.stringify({ archived }) });
      setNotice(archived ? "Komponent zarchiwizowano." : "Komponent przywrócono.");
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function toggleHistory(component: Component) {
    if (histories[component.id]) {
      setHistories((current) => { const next = { ...current }; delete next[component.id]; return next; });
      return;
    }
    try {
      const response = await apiRequest<{ history: History[] }>(`/api/v1/components/${component.id}/price-history/`);
      setHistories((current) => ({ ...current, [component.id]: response.history }));
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  return (
    <div className="app-page">
      {user && <AppNav user={user} />}
      <main className="content-wrap catalog-workspace">
        <nav className="breadcrumbs" aria-label="Okruszki nawigacyjne"><Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span><span>Katalog komponentów</span></nav>
        <div className="page-heading project-heading"><div><p className="eyebrow">Katalog firmy</p><h1>Komponenty</h1><p className="intro">Wspólna lista części. Cena katalogowa nie zmienia wcześniejszych pozycji w projektach.</p></div><div className="project-list-actions"><label className="checkbox-line"><input checked={includeArchived} onChange={(event) => { setOffset(0); setIncludeArchived(event.target.checked); }} type="checkbox" />Pokaż zarchiwizowane</label>{canManage && <button className="button button-primary" onClick={() => { setEditingId(null); setDraft(emptyDraft(defaultCurrency)); setEditorOpen(true); }} type="button">+ Dodaj komponent</button>}</div></div>
        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        <section className="catalog-toolbar"><label htmlFor="catalog-search">Szukaj po nazwie, producencie, numerze lub dostawcy</label><input id="catalog-search" onChange={(event) => { setOffset(0); setSearch(event.target.value); }} placeholder="np. serwomotor, ACME, M-104" value={search} /></section>
        {canManage && editorOpen && <Modal size="large" title={editingId ? "Edytuj komponent" : "Dodaj komponent"} onClose={cancelEdit}><form className="catalog-editor resource-create-card" onSubmit={saveComponent}>
          <div className="section-heading"><h2>{editingId ? "Edytuj komponent" : "Dodaj komponent"}</h2>{editingId && <button className="button button-quiet" onClick={cancelEdit} type="button">Anuluj</button>}</div>
          <div className="catalog-form-grid">
            <label>Nazwa<input maxLength={240} onChange={(event) => setField("name", event.target.value)} required value={draft.name} /></label>
            <label>Producent<input maxLength={200} onChange={(event) => setField("manufacturer", event.target.value)} value={draft.manufacturer} /></label>
            <label>Numer katalogowy<input maxLength={160} onChange={(event) => setField("part_number", event.target.value)} value={draft.part_number} /></label>
            <label>Dostawca<input maxLength={240} onChange={(event) => setField("supplier", event.target.value)} value={draft.supplier} /></label>
            <label>Cena jednostkowa<input min="0" onChange={(event) => setField("default_unit_price", event.target.value)} placeholder="Puste pole = cena nieznana" step="0.0001" type="number" value={draft.default_unit_price} /></label>
            <label>Waluta<input maxLength={3} onChange={(event) => setField("currency", event.target.value.toUpperCase())} required value={draft.currency} /></label>
            <label>Podstawa ceny<select onChange={(event) => setField("tax_basis", event.target.value as Draft["tax_basis"])} value={draft.tax_basis}><option value="unknown">Nieznana</option><option value="net">Netto</option><option value="gross">Brutto</option></select></label>
            <label>Link produktowy<input maxLength={2048} onChange={(event) => setField("product_url", event.target.value)} type="url" value={draft.product_url} /></label>
            <label>Link do zdjęcia<input maxLength={2048} onChange={(event) => setField("photo_url", event.target.value)} type="url" value={draft.photo_url} /></label>
            <label>Link do dokumentacji<input maxLength={2048} onChange={(event) => setField("documentation_url", event.target.value)} type="url" value={draft.documentation_url} /></label>
            <label className="catalog-description-field">Opis<textarea maxLength={10000} onChange={(event) => setField("description", event.target.value)} rows={3} value={draft.description} /></label>
          </div>
          <button className="button button-primary" disabled={pending} type="submit">{pending ? "Zapisywanie…" : editingId ? "Zapisz komponent" : "Dodaj do katalogu"}</button>
        </form></Modal>}
        {!canManage && <p className="notice">Katalog możesz przeglądać. Właściciel lub administrator firmy zarządza jego wspólnymi pozycjami.</p>}
        {components.length ? <section className="catalog-list" aria-label="Komponenty katalogu">{components.map((component) => <article className={`catalog-card${component.is_archived ? " is-archived" : ""}`} key={component.id}>
          <div className="catalog-card-main"><div className="catalog-card-title"><div><h2>{component.name}</h2>{component.is_archived && <span className="role-badge">Zarchiwizowany</span>}</div><strong>{formatPrice(component.default_unit_price, component.currency)}</strong></div>
            {(component.manufacturer || component.part_number || component.supplier) && <p>{[component.manufacturer, component.part_number, component.supplier].filter(Boolean).join(" · ")}</p>}
            {component.description && <p className="catalog-description">{component.description}</p>}
            <div className="catalog-links">{component.product_url && <a href={component.product_url} rel="noopener noreferrer" target="_blank">Produkt</a>}{component.photo_url && <a href={component.photo_url} rel="noopener noreferrer" target="_blank">Zdjęcie</a>}{component.documentation_url && <a href={component.documentation_url} rel="noopener noreferrer" target="_blank">Dokumentacja</a>}<span>{component.tax_basis === "net" ? "Netto" : component.tax_basis === "gross" ? "Brutto" : "Podstawa nieznana"}</span></div>
          </div>
          <div className="catalog-card-actions">{canManage && <button className="button button-quiet" onClick={() => beginEdit(component)} type="button">Edytuj</button>}<button className="button button-quiet" onClick={() => void toggleHistory(component)} type="button">Historia cen</button>{canManage && <button className="button button-quiet" onClick={() => void setArchived(component)} type="button">{component.is_archived ? "Przywróć" : "Archiwizuj"}</button>}</div>
          {histories[component.id] && <section className="price-history-panel"><h3>Historia ceny katalogowej</h3>{histories[component.id].length ? <ul>{histories[component.id].map((entry) => <li key={entry.id}><span>{formatPrice(entry.old_amount, entry.old_currency || component.currency)} → {formatPrice(entry.new_amount, entry.new_currency)}</span><small>{entry.actor_name} · {new Date(entry.created_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw" })}</small></li>)}</ul> : <p className="empty-inline">Brak zmian cen.</p>}</section>}
        </article>)}</section> : <section className="empty-card"><h2>Brak komponentów</h2><p>{includeArchived ? "Nie znaleziono komponentów dla tego wyszukiwania." : "Dodaj pierwszy komponent do wspólnego katalogu firmy."}</p></section>}
        <nav className="pagination-controls" aria-label="Stronicowanie katalogu"><button className="button button-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 50))} type="button">Poprzednie</button><span>Pozycje {components.length ? offset + 1 : 0}–{offset + components.length}</span><button className="button button-secondary" disabled={nextOffset === null} onClick={() => nextOffset !== null && setOffset(nextOffset)} type="button">Następne</button></nav>
      </main>
    </div>
  );
}

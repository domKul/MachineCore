"use client";

import Link from "next/link";
import { type FormEvent, useCallback, useEffect, useRef, useState } from "react";

import { WarehouseReportActions } from "@/components/warehouse-report-actions";
import { WarehouseQrDownload } from "@/components/warehouse-qr-download";
import { warehousePartPath } from "@/lib/warehouse-qr";
import { apiErrorMessage, apiRequest, RequestError } from "@/lib/api";

type Component = {
  id: string;
  warehouse_number: string;
  stock_quantity: number;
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
type Draft = Omit<Component, "id" | "is_archived" | "default_unit_price" | "warehouse_number" | "stock_quantity"> & {
  default_unit_price: string;
};
const PAGE_SIZE = 10;

function emptyDraft(currency = "PLN"): Draft {
  return { name: "", manufacturer: "", part_number: "", description: "", default_unit_price: "", currency, tax_basis: "unknown", supplier: "", product_url: "", photo_url: "", documentation_url: "" };
}

function formatPrice(value: string | null, currency: string) {
  if (value === null) return "Cena nieznana";
  return `${value} ${currency}`;
}

export default function CatalogWorkspace() {
  const editorRef = useRef<HTMLElement>(null);
  const [components, setComponents] = useState<Component[]>([]);
  const [canManage, setCanManage] = useState(false);
  const [defaultCurrency, setDefaultCurrency] = useState("PLN");
  const [draft, setDraft] = useState<Draft>(emptyDraft());
  const [initialStock, setInitialStock] = useState("0");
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
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await apiRequest<{ components: Component[]; can_manage_catalog: boolean; default_currency: string; next_offset: number | null }>(
          `/api/v1/components/?q=${encodeURIComponent(search)}&include_archived=${includeArchived}&limit=${PAGE_SIZE}&offset=${offset}`,
        );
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

  useEffect(() => {
    if (editorOpen) editorRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [editorOpen, editingId]);

  function setField<K extends keyof Draft>(key: K, value: Draft[K]) {
    setDraft((current) => ({ ...current, [key]: value }));
  }

  function beginEdit(component: Component) {
    setEditingId(component.id);
    setDraft({
      name: component.name, manufacturer: component.manufacturer, part_number: component.part_number,
      description: component.description, default_unit_price: component.default_unit_price ?? "",
      currency: component.currency, tax_basis: component.tax_basis, supplier: component.supplier,
      product_url: component.product_url, photo_url: component.photo_url, documentation_url: component.documentation_url,
    });
    setEditorOpen(true);
  }

  function cancelEdit() {
    setEditingId(null);
    setDraft(emptyDraft(defaultCurrency));
    setInitialStock("0");
    setEditorOpen(false);
  }

  async function saveComponent(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    setPending(true);
    const payload = {
      ...draft,
      default_unit_price: draft.default_unit_price.trim() || null,
      ...(!editingId ? { initial_stock_quantity: Number(initialStock) } : {}),
    };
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

  async function deleteComponent(component: Component) {
    if (!window.confirm(`Trwale usunąć „${component.name}”? Historia ceny, ruchy i usunięte wcześniej pozycje folderów tej części zostaną skasowane. Tej operacji nie można cofnąć.`)) return;
    setError("");
    setNotice("");
    setPending(true);
    try {
      await apiRequest(`/api/v1/components/${component.id}/`, { method: "DELETE" });
      setExpandedId(null);
      setHistories(current => {
        const next = { ...current };
        delete next[component.id];
        return next;
      });
      setNotice("Komponent został trwale usunięty.");
      if (components.length === 1 && offset > 0) setOffset(Math.max(0, offset - PAGE_SIZE));
      else await load();
    } catch (requestError) {
      const details = requestError instanceof RequestError ? requestError.fields.non_field_errors : null;
      setError(Array.isArray(details) ? details.map(String).join(" ") : apiErrorMessage(requestError));
    }
    finally { setPending(false); }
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

  const editorRow = <tr className="catalog-edit-row" key="catalog-editor">
    <td data-label="Komponent"><div className="catalog-main-fields"><input aria-label="Nazwa komponentu" autoFocus maxLength={240} onChange={(event) => setField("name", event.target.value)} placeholder="Nazwa komponentu" required value={draft.name} /><input aria-label="Producent" maxLength={200} onChange={(event) => setField("manufacturer", event.target.value)} placeholder="Producent" value={draft.manufacturer} /><input aria-label="Numer katalogowy" maxLength={160} onChange={(event) => setField("part_number", event.target.value)} placeholder="Nr katalogowy" value={draft.part_number} /></div></td>
    <td data-label="Dostawca"><input aria-label="Dostawca" maxLength={240} onChange={(event) => setField("supplier", event.target.value)} placeholder="Dostawca" value={draft.supplier} /></td>
    <td data-label="Cena i podstawa"><div className="catalog-price-fields"><input aria-label="Cena jednostkowa" min="0" onChange={(event) => setField("default_unit_price", event.target.value)} placeholder="Cena" step="0.0001" type="number" value={draft.default_unit_price} /><div><input aria-label="Waluta" maxLength={3} onChange={(event) => setField("currency", event.target.value.toUpperCase())} required value={draft.currency} /><select aria-label="Podstawa ceny" onChange={(event) => setField("tax_basis", event.target.value as Draft["tax_basis"])} value={draft.tax_basis}><option value="unknown">—</option><option value="net">Netto</option><option value="gross">Brutto</option></select></div></div></td>
    <td data-label="Szczegóły"><details className="catalog-entry-details"><summary>Opis i linki</summary><div>
      <label>Opis<textarea maxLength={10000} onChange={(event) => setField("description", event.target.value)} rows={3} value={draft.description} /></label>
      <label>Link produktowy<input maxLength={2048} onChange={(event) => setField("product_url", event.target.value)} type="url" value={draft.product_url} /></label>
      <label>Link do zdjęcia<input maxLength={2048} onChange={(event) => setField("photo_url", event.target.value)} type="url" value={draft.photo_url} /></label>
      <label>Link do dokumentacji<input maxLength={2048} onChange={(event) => setField("documentation_url", event.target.value)} type="url" value={draft.documentation_url} /></label>
    </div></details></td>
    <td data-label="Akcje"><div className="catalog-row-actions"><button className="button button-primary button-small" disabled={pending} type="submit">{pending ? "Zapisywanie…" : editingId ? "Zapisz" : "Dodaj"}</button><button className="button button-quiet button-small" disabled={pending} onClick={cancelEdit} type="button">Anuluj</button></div></td>
  </tr>;

  return (
    <div className="app-page">
      <main className="content-wrap catalog-workspace">
        <nav className="breadcrumbs" aria-label="Okruszki nawigacyjne"><Link href="/app/projects">Projekty</Link><span aria-hidden="true">/</span><span>Katalog komponentów</span></nav>
        <div className="page-heading project-heading"><div><p className="eyebrow">Katalog firmy</p><h1>Komponenty</h1><p className="intro">Wspólna lista części. Cena katalogowa nie zmienia wcześniejszych pozycji w projektach.</p></div><div className="project-list-actions"><label className="checkbox-line"><input checked={includeArchived} onChange={(event) => { setOffset(0); setIncludeArchived(event.target.checked); }} type="checkbox" />Pokaż zarchiwizowane</label>{canManage && <button className="button button-primary" onClick={() => { setEditingId(null); setDraft(emptyDraft(defaultCurrency)); setEditorOpen(true); }} type="button">+ Dodaj komponent</button>}</div></div>
        <WarehouseReportActions canManage={canManage} />
        {error && <p className="form-error" role="alert">{error}</p>}
        {notice && <p className="notice" role="status">{notice}</p>}
        <section className="catalog-toolbar"><label htmlFor="catalog-search">Szukaj po nazwie, producencie, numerze lub dostawcy</label><input id="catalog-search" onChange={(event) => { setOffset(0); setSearch(event.target.value); }} placeholder="np. serwomotor, ACME, M-104" value={search} /></section>
        {!canManage && <p className="notice">Katalog możesz przeglądać. Administrator firmy zarządza jego wspólnymi pozycjami.</p>}
        {canManage && editorOpen && <section className="catalog-editor-panel" ref={editorRef}>
          <h2>{editingId ? "Edytuj część" : "Nowa część"}</h2>
          <form onSubmit={saveComponent}>
            {!editingId && <div className="form-stack">
              <label htmlFor="initial-stock">Stan początkowy (szt.)</label>
              <input id="initial-stock" type="number" min="0" max="2147483647" step="1" required
                value={initialStock} onChange={(event) => setInitialStock(event.target.value)} />
            </div>}
            <div className="catalog-table-scroll"><table className="catalog-table">
            <tbody>{editorRow}</tbody>
          </table></div></form>
        </section>}
        {components.length ? <section className="catalog-cards" aria-label="Części katalogu">
          {components.map(component => {
            const expanded = expandedId === component.id;
            return (
              <article className={`catalog-card ${component.is_archived ? "is-archived" : ""}`} key={component.id}>
                <h2 className="catalog-card-title">
                  <button className="catalog-expand-button" type="button" aria-expanded={expanded}
                    aria-controls={`catalog-details-${component.id}`}
                    onClick={() => setExpandedId(current => current === component.id ? null : component.id)}>
                    <span>{component.name}</span><span className="catalog-expand-chevron" aria-hidden="true" />
                  </button>
                </h2>
                <div id={`catalog-details-${component.id}`} className={`catalog-expand-content ${expanded ? "is-expanded" : ""}`}
                  inert={!expanded} aria-hidden={!expanded}>
                  <div className="catalog-expand-inner">
                    <div className="catalog-card-heading">
                      <p className="eyebrow">ID {component.warehouse_number}</p>
                      <span className="catalog-stock-badge">{component.stock_quantity} szt.</span>
                    </div>
                    {component.is_archived && <span className="catalog-archived-label">Zarchiwizowany</span>}
                    <dl className="catalog-card-data">
                      <div><dt>Producent</dt><dd>{component.manufacturer || "—"}</dd></div>
                      <div><dt>Numer producenta</dt><dd>{component.part_number || "—"}</dd></div>
                      <div><dt>Dostawca</dt><dd>{component.supplier || "—"}</dd></div>
                      <div><dt>Cena katalogowa</dt><dd>{formatPrice(component.default_unit_price, component.currency)} · {component.tax_basis === "net" ? "Netto" : component.tax_basis === "gross" ? "Brutto" : "Podstawa nieznana"}</dd></div>
                      <div className="catalog-card-description"><dt>Opis</dt><dd>{component.description || "—"}</dd></div>
                    </dl>
                    <div className="catalog-links">
                      {component.product_url && <a href={component.product_url} rel="noopener noreferrer" target="_blank">Produkt</a>}
                      {component.photo_url && <a href={component.photo_url} rel="noopener noreferrer" target="_blank">Zdjęcie</a>}
                      {component.documentation_url && <a href={component.documentation_url} rel="noopener noreferrer" target="_blank">Dokumentacja</a>}
                    </div>
                    <div className="catalog-card-actions">
                      <WarehouseQrDownload number={component.warehouse_number} name={component.name} />
                      {!component.is_archived && <Link className="button button-quiet" href={warehousePartPath(component.warehouse_number) ?? "/app/warehouse"}>Magazyn</Link>}
                      <button className="button button-quiet" onClick={() => void toggleHistory(component)} type="button">Historia ceny</button>
                      {canManage && <>
                        <button className="button button-quiet" onClick={() => beginEdit(component)} type="button">Edytuj</button>
                        <button className="button button-quiet" onClick={() => void setArchived(component)} type="button">{component.is_archived ? "Przywróć" : "Archiwizuj"}</button>
                        <button className="button button-danger-quiet" disabled={pending} onClick={() => void deleteComponent(component)} type="button">Usuń trwale</button>
                      </>}
                    </div>
                    {histories[component.id] && <section className="price-history-panel">
                      <h3>Historia ceny katalogowej</h3>
                      {histories[component.id].length ? <ul>{histories[component.id].map(entry => <li key={entry.id}>
                        <span>{formatPrice(entry.old_amount, entry.old_currency || component.currency)} → {formatPrice(entry.new_amount, entry.new_currency)}</span>
                        <small>{entry.actor_name} · {new Date(entry.created_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw" })}</small>
                      </li>)}</ul> : <p className="empty-inline">Brak zmian cen.</p>}
                    </section>}
                  </div>
                </div>
              </article>
            );
          })}
        </section> : !editorOpen && <section className="empty-card"><h2>Brak komponentów</h2><p>{search || includeArchived ? "Nie znaleziono części dla tego wyszukiwania." : "Dodaj pierwszy komponent do wspólnego katalogu firmy."}</p></section>}
        <nav className="pagination-controls" aria-label="Stronicowanie katalogu"><button className="button button-secondary" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))} type="button">Poprzednie</button><span>Pozycje {components.length ? offset + 1 : 0}–{offset + components.length}</span><button className="button button-secondary" disabled={nextOffset === null} onClick={() => nextOffset !== null && setOffset(nextOffset)} type="button">Następne</button></nav>
      </main>
    </div>
  );
}

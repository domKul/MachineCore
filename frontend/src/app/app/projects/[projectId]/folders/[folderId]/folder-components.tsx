"use client";

import Link from "next/link";
import { type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { Modal } from "@/components/modal";

type Component = { id: string; name: string; manufacturer: string; part_number: string; warehouse_number: string; stock_quantity: number; default_unit_price: string | null; currency: string; tax_basis: string; is_archived: boolean };
type FolderComponent = { id: string; component_id: string; from_stock: boolean; component_name: string; manufacturer: string; part_number: string; quantity: string; unit: string; unit_price: string | null; currency: string; tax_basis: string; item_url: string; amount: string | null; is_archived: boolean };
type Total = { currency: string; tax_basis: string; unit: string; amount: string | null; priced_count: number; missing_price_count: number };
type History = { id: string; old_amount: string | null; new_amount: string | null; old_currency: string; new_currency: string; old_tax_basis: string; new_tax_basis: string; source: string; actor_name: string; created_at: string };

function money(value: string | null, currency: string) {
  if (value === null) return "Brak ceny";
  try {
    return new Intl.NumberFormat("pl-PL", { style: "currency", currency }).format(Number(value));
  } catch {
    return `${value} ${currency}`;
  }
}

export default function FolderComponents({ folderId, editable }: { folderId: string; editable: boolean }) {
  const [rows, setRows] = useState<FolderComponent[]>([]);
  const [totals, setTotals] = useState<Total[]>([]);
  const [catalog, setCatalog] = useState<Component[]>([]);
  const [search, setSearch] = useState("");
  const [componentId, setComponentId] = useState("");
  const [fromStock, setFromStock] = useState(false);
  const [quantity, setQuantity] = useState("1");
  const [unit, setUnit] = useState("szt.");
  const [overridePrice, setOverridePrice] = useState(false);
  const [unitPrice, setUnitPrice] = useState("");
  const [priceUnknown, setPriceUnknown] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<Record<string, History[]>>({});
  const [adding, setAdding] = useState(false);
  const [editing, setEditing] = useState<FolderComponent | null>(null);
  const [editQuantity, setEditQuantity] = useState("");
  const [editUnit, setEditUnit] = useState("");
  const [editPrice, setEditPrice] = useState("");
  const [editCurrency, setEditCurrency] = useState("");
  const [editTax, setEditTax] = useState("unknown");
  const [editUrl, setEditUrl] = useState("");

  const load = useCallback(async () => {
    try {
      const [rowResult, catalogResult] = await Promise.all([
        apiRequest<{ components: FolderComponent[]; totals: Total[] }>(`/api/v1/folders/${folderId}/components/`),
        apiRequest<{ components: Component[] }>(`/api/v1/components/?q=${encodeURIComponent(search)}&limit=100`),
      ]);
      setRows(rowResult.components);
      setTotals(rowResult.totals);
      setCatalog(catalogResult.components);
      if (componentId && !catalogResult.components.some((component) => component.id === componentId)) {
        setComponentId("");
      }
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [componentId, folderId, search]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  const selectedComponent = catalog.find((component) => component.id === componentId);

  async function addComponent(event: FormEvent<HTMLFormElement>): Promise<boolean> {
    event.preventDefault();
    if (!componentId) return false;
    setError("");
    const body: Record<string, string | boolean | null> = { component_id: componentId, quantity, unit: fromStock ? "szt." : unit, from_stock: fromStock };
    if (overridePrice) body.unit_price = priceUnknown ? null : unitPrice;
    try {
      await apiRequest(`/api/v1/folders/${folderId}/components/`, { method: "POST", body: JSON.stringify(body) });
      setComponentId("");
      setFromStock(false);
      setQuantity("1");
      setUnit("szt.");
      setOverridePrice(false);
      setUnitPrice("");
      setPriceUnknown(false);
      await load();
      return true;
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
    return false;
  }

  function editRow(row: FolderComponent) {
    setEditing(row); setEditQuantity(row.quantity); setEditUnit(row.unit); setEditPrice(row.unit_price ?? "");
    setEditCurrency(row.currency); setEditTax(row.tax_basis); setEditUrl(row.item_url);
  }

  async function saveRow(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!editing) return;
    try {
      await apiRequest(`/api/v1/folder-components/${editing.id}/`, {
        method: "PATCH",
        body: JSON.stringify({ quantity: editQuantity, unit: editUnit, unit_price: editPrice.trim() || null, currency: editCurrency, tax_basis: editTax, item_url: editUrl }),
      });
      setEditing(null);
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function removeRow(row: FolderComponent) {
    if (!window.confirm(`Usunąć „${row.component_name}” z tego folderu? ${row.from_stock ? "Sztuki wrócą na stan magazynowy. " : ""}Historia ceny pozostanie zachowana.`)) return;
    try {
      await apiRequest(`/api/v1/folder-components/${row.id}/`, { method: "DELETE" });
      await load();
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  async function toggleHistory(row: FolderComponent) {
    if (history[row.id]) {
      setHistory((current) => { const next = { ...current }; delete next[row.id]; return next; });
      return;
    }
    try {
      const result = await apiRequest<{ history: History[] }>(`/api/v1/folder-components/${row.id}/price-history/`);
      setHistory((current) => ({ ...current, [row.id]: result.history }));
    } catch (requestError) { setError(apiErrorMessage(requestError)); }
  }

  return (
    <section className="resource-panel component-panel" aria-labelledby="components-heading">
      <div className="section-heading"><div><h2 id="components-heading">Komponenty</h2><p>Katalog firmy i ceny przyjęte w tym folderze.</p></div><Link className="button button-secondary" href="/app/components">Otwórz katalog</Link></div>
      {error && <p className="form-error" role="alert">{error}</p>}
      {editable && <button className="button button-primary" onClick={() => setAdding(true)} type="button">+ Dodaj pozycję z katalogu</button>}
      {editable && adding && <Modal title="Dodaj pozycję z katalogu" onClose={() => setAdding(false)}><form className="form-stack component-add-form" onSubmit={async (event) => { if (await addComponent(event)) setAdding(false); }}>
        {error && <p className="form-error" role="alert">{error}</p>}
        <label htmlFor="component-source">Źródło komponentu</label>
        <select id="component-source" value={fromStock ? "stock" : "other"} onChange={(event) => {
          setFromStock(event.target.value === "stock"); setComponentId(""); setQuantity("1"); setUnit("szt.");
        }}>
          <option value="other">Inny · bez pobrania z magazynu</option>
          <option value="stock">Ze stanu magazynowego</option>
        </select>
        <label htmlFor="component-search">Wyszukaj komponent</label>
        <input id="component-search" onChange={(event) => setSearch(event.target.value)} placeholder="Nazwa, producent, numer lub ID magazynowe" value={search} />
        <label htmlFor="component-select">Komponent</label>
        <select id="component-select" onChange={(event) => setComponentId(event.target.value)} required value={componentId}>
          <option value="">Wybierz z katalogu</option>
          {catalog.filter(component => !fromStock || component.stock_quantity > 0).map((component) => <option key={component.id} value={component.id}>{component.name}{component.part_number ? ` · ${component.part_number}` : ""}{fromStock ? ` · ID ${component.warehouse_number} · ${component.stock_quantity} szt.` : ` · ${money(component.default_unit_price, component.currency)}`}</option>)}
        </select>
        <div className="component-add-fields">
          <label>Ilość<input min={fromStock ? 1 : "0.0001"} max={fromStock ? selectedComponent?.stock_quantity : undefined} onChange={(event) => setQuantity(event.target.value)} required step={fromStock ? 1 : "0.0001"} type="number" value={quantity} /></label>
          <label>Jednostka<input disabled={fromStock} maxLength={32} onChange={(event) => setUnit(event.target.value)} required value={unit} /></label>
        </div>
        {fromStock && <p className="form-hint">Po dodaniu ilość zostanie odjęta ze stanu magazynowego.</p>}
        <label className="checkbox-line"><input checked={overridePrice} onChange={(event) => setOverridePrice(event.target.checked)} type="checkbox" />Ustaw osobną cenę dla tego projektu</label>
        {overridePrice && <div className="component-add-fields">
          <label>Cena jednostkowa<input disabled={priceUnknown} min="0" onChange={(event) => setUnitPrice(event.target.value)} step="0.0001" type="number" value={unitPrice} /></label>
          <label className="checkbox-line"><input checked={priceUnknown} onChange={(event) => setPriceUnknown(event.target.checked)} type="checkbox" />Cena nieznana</label>
        </div>}
        {selectedComponent && !overridePrice && <p className="form-hint">Pozycja skopiuje cenę katalogową {money(selectedComponent.default_unit_price, selectedComponent.currency)}. Późniejsze zmiany katalogu nie zmienią tej pozycji.</p>}
        {catalog.length === 0 && <p className="empty-inline">Nie znaleziono aktywnych komponentów. Osoba zarządzająca katalogiem może dodać nowy.</p>}
        <div className="form-actions"><button className="button button-quiet" onClick={() => setAdding(false)} type="button">Anuluj</button><button className="button button-primary" disabled={!componentId} type="submit">Dodaj do folderu</button></div>
      </form></Modal>}
      {rows.length ? <div className="component-table-wrap"><table className="component-table"><thead><tr><th>Komponent</th><th>Ilość</th><th>Cena jednostkowa</th><th>Wartość</th><th>Link</th><th>Akcje</th></tr></thead><tbody>
        {rows.map((row) => <tr key={row.id}>
          <td><strong>{row.component_name}</strong>{row.part_number && <small>{row.manufacturer} · {row.part_number}</small>}<small>{row.from_stock ? "Ze stanu magazynowego" : "Inny"}</small><small>{row.tax_basis === "net" ? "Netto" : row.tax_basis === "gross" ? "Brutto" : "Podstawa nieznana"}</small></td>
          <td>{row.quantity} {row.unit}</td>
          <td>{money(row.unit_price, row.currency)}</td>
          <td>{money(row.amount, row.currency)}</td>
          <td>{row.item_url ? <a href={row.item_url} rel="noopener noreferrer" target="_blank">Otwórz</a> : "—"}</td>
          <td><div className="component-row-actions">{editable && <button className="button button-quiet" onClick={() => editRow(row)} type="button">Edytuj</button>}<button className="button button-quiet" onClick={() => void toggleHistory(row)} type="button">Historia</button>{editable && <button className="button button-danger-quiet" onClick={() => void removeRow(row)} type="button">Usuń</button>}</div></td>
        </tr>)}
      </tbody></table>
      {rows.map((row) => history[row.id] && <section className="price-history-panel" key={`${row.id}-history`}><h3>Historia ceny · {row.component_name}</h3>{history[row.id].length ? <ul>{history[row.id].map((entry) => <li key={entry.id}><span>{entry.old_amount ?? "—"} {entry.old_currency} → {entry.new_amount ?? "—"} {entry.new_currency}</span><small>{entry.actor_name} · {new Date(entry.created_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw" })}</small></li>)}</ul> : <p className="empty-inline">Brak zmian cen.</p>}</section>)}
      </div> : <div className="empty-card compact-empty"><h3>Brak komponentów w folderze</h3><p>Dodaj pozycję z katalogu firmy.</p></div>}
      {totals.length > 0 && <section className="cost-totals" aria-label="Podsumowanie kosztów"><h3>Podsumowanie kosztów</h3><ul>{totals.map((total) => <li key={`${total.currency}-${total.tax_basis}-${total.unit}`}><span>{total.tax_basis === "net" ? "Netto" : total.tax_basis === "gross" ? "Brutto" : "Podstawa nieznana"} · {total.currency} · {total.unit}</span><strong>{money(total.amount, total.currency)}</strong>{total.missing_price_count > 0 && <small>{total.missing_price_count} pozycji bez ceny</small>}</li>)}</ul></section>}
      {editing && <Modal title={`Edytuj: ${editing.component_name}`} onClose={() => setEditing(null)}><form className="form-stack" onSubmit={saveRow}>
        {error && <p className="form-error" role="alert">{error}</p>}
        <label htmlFor="edit-component-quantity">Ilość</label><input id="edit-component-quantity" min={editing.from_stock ? 1 : "0.0001"} onChange={(event) => setEditQuantity(event.target.value)} required step={editing.from_stock ? 1 : "0.0001"} type="number" value={editQuantity} />
        {editing.from_stock && <p className="form-hint">Zmiana ilości odpowiednio zmieni stan magazynowy.</p>}
        <label htmlFor="edit-component-unit">Jednostka</label><input id="edit-component-unit" disabled={editing.from_stock} maxLength={32} onChange={(event) => setEditUnit(event.target.value)} required value={editUnit} />
        <label htmlFor="edit-component-price">Cena jednostkowa (puste pole oznacza brak ceny)</label><input id="edit-component-price" min="0" onChange={(event) => setEditPrice(event.target.value)} step="0.0001" type="number" value={editPrice} />
        <label htmlFor="edit-component-currency">Waluta</label><input id="edit-component-currency" maxLength={3} onChange={(event) => setEditCurrency(event.target.value.toUpperCase())} required value={editCurrency} />
        <label htmlFor="edit-component-tax">Podstawa ceny</label><select id="edit-component-tax" onChange={(event) => setEditTax(event.target.value)} value={editTax}><option value="unknown">Nieznana</option><option value="net">Netto</option><option value="gross">Brutto</option></select>
        <label htmlFor="edit-component-url">Link (opcjonalnie)</label><input id="edit-component-url" maxLength={2048} onChange={(event) => setEditUrl(event.target.value)} type="url" value={editUrl} />
        <div className="form-actions"><button className="button button-quiet" onClick={() => setEditing(null)} type="button">Anuluj</button><button className="button button-primary" type="submit">Zapisz pozycję</button></div>
      </form></Modal>}
    </section>
  );
}

"use client";

import { type FormEvent, useCallback, useEffect, useState } from "react";

import { apiErrorMessage, apiRequest } from "@/lib/api";
import { Modal } from "@/components/modal";

type Note = { id: string; title: string; content: string; created_by_name: string; updated_at: string };
type FolderLink = { id: string; title: string; description: string; url: string; created_by_name: string };

export default function FolderNotesLinks({ folderId, editable }: { folderId: string; editable: boolean }) {
  const [notes, setNotes] = useState<Note[]>([]);
  const [links, setLinks] = useState<FolderLink[]>([]);
  const [noteTitle, setNoteTitle] = useState("");
  const [noteContent, setNoteContent] = useState("");
  const [linkTitle, setLinkTitle] = useState("");
  const [linkDescription, setLinkDescription] = useState("");
  const [linkUrl, setLinkUrl] = useState("");
  const [error, setError] = useState("");
  const [editor, setEditor] = useState<"note" | "link" | null>(null);
  const [editingId, setEditingId] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [noteResult, linkResult] = await Promise.all([
        apiRequest<{ notes: Note[] }>(`/api/v1/folders/${folderId}/notes/`),
        apiRequest<{ links: FolderLink[] }>(`/api/v1/folders/${folderId}/links/`),
      ]);
      setNotes(noteResult.notes);
      setLinks(linkResult.links);
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }, [folderId]);

  useEffect(() => {
    const timer = window.setTimeout(() => void load(), 0);
    return () => window.clearTimeout(timer);
  }, [load]);

  async function createNote(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await apiRequest(editingId ? `/api/v1/notes/${editingId}/` : `/api/v1/folders/${folderId}/notes/`, {
        method: editingId ? "PATCH" : "POST",
        body: JSON.stringify({ title: noteTitle, content: noteContent }),
      });
      setNoteTitle("");
      setNoteContent("");
      setEditingId(null); setEditor(null);
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  async function createLink(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await apiRequest(editingId ? `/api/v1/links/${editingId}/` : `/api/v1/folders/${folderId}/links/`, {
        method: editingId ? "PATCH" : "POST",
        body: JSON.stringify({ title: linkTitle, description: linkDescription, url: linkUrl }),
      });
      setLinkTitle("");
      setLinkDescription("");
      setLinkUrl("");
      setEditingId(null); setEditor(null);
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  function openNote(note?: Note) { setEditingId(note?.id ?? null); setNoteTitle(note?.title ?? ""); setNoteContent(note?.content ?? ""); setEditor("note"); }
  function openLink(link?: FolderLink) { setEditingId(link?.id ?? null); setLinkTitle(link?.title ?? ""); setLinkUrl(link?.url ?? ""); setLinkDescription(link?.description ?? ""); setEditor("link"); }

  async function remove(resource: "notes" | "links", id: string, label: string) {
    if (!window.confirm(`Usunąć ${label}?`)) return;
    try {
      await apiRequest(`/api/v1/${resource}/${id}/`, { method: "DELETE" });
      await load();
    } catch (requestError) {
      setError(apiErrorMessage(requestError));
    }
  }

  return (
    <section className="resource-panel" aria-labelledby="notes-links-heading">
      <div className="section-heading"><div><h2 id="notes-links-heading">Notatki i linki</h2><p>Treści są zapisywane jako zwykły tekst.</p></div>{editable && <div className="file-actions"><button className="button button-secondary" onClick={() => openNote()} type="button">+ Notatka</button><button className="button button-primary" onClick={() => openLink()} type="button">+ Link</button></div>}</div>
      {error && <p className="form-error" role="alert">{error}</p>}
      <div className="notes-list">
        <section aria-labelledby="notes-list-heading">
          <h3 id="notes-list-heading">Notatki</h3>
          {notes.length ? notes.map((note) => (
            <article className="note-card" key={note.id}>
              <div className="section-heading"><h4>{note.title}</h4>{editable && <div className="file-actions"><button className="button button-quiet" onClick={() => openNote(note)} type="button">Edytuj</button><button className="button button-danger-quiet" onClick={() => void remove("notes", note.id, `notatkę „${note.title}”`)} type="button">Usuń</button></div>}</div>
              <p className="note-content">{note.content}</p>
              <small>{note.created_by_name} · {new Date(note.updated_at).toLocaleString("pl-PL", { timeZone: "Europe/Warsaw" })}</small>
            </article>
          )) : <p className="empty-inline">Brak notatek.</p>}
        </section>
        <section aria-labelledby="links-list-heading">
          <h3 id="links-list-heading">Linki</h3>
          {links.length ? links.map((link) => (
            <article className="note-card link-card" key={link.id}>
              <div className="section-heading"><h4><a href={link.url} rel="noopener noreferrer" target="_blank">{link.title}</a></h4>{editable && <div className="file-actions"><button className="button button-quiet" onClick={() => openLink(link)} type="button">Edytuj</button><button className="button button-danger-quiet" onClick={() => void remove("links", link.id, `link „${link.title}”`)} type="button">Usuń</button></div>}</div>
              {link.description && <p>{link.description}</p>}
              <small>{link.created_by_name}</small>
            </article>
          )) : <p className="empty-inline">Brak linków.</p>}
        </section>
      </div>
      {editor === "note" && <Modal title={editingId ? "Edytuj notatkę" : "Nowa notatka"} onClose={() => setEditor(null)}><form className="form-stack" onSubmit={createNote}><label htmlFor="note-title">Tytuł</label><input id="note-title" maxLength={200} onChange={(event) => setNoteTitle(event.target.value)} required value={noteTitle} /><label htmlFor="note-content">Treść</label><textarea id="note-content" maxLength={50000} onChange={(event) => setNoteContent(event.target.value)} required rows={7} value={noteContent} /><div className="form-actions"><button className="button button-quiet" onClick={() => setEditor(null)} type="button">Anuluj</button><button className="button button-primary" type="submit">Zapisz notatkę</button></div></form></Modal>}
      {editor === "link" && <Modal title={editingId ? "Edytuj link" : "Nowy link"} onClose={() => setEditor(null)}><form className="form-stack" onSubmit={createLink}><label htmlFor="link-title">Tytuł</label><input id="link-title" maxLength={200} onChange={(event) => setLinkTitle(event.target.value)} required value={linkTitle} /><label htmlFor="link-url">Adres HTTP lub HTTPS</label><input id="link-url" maxLength={2048} onChange={(event) => setLinkUrl(event.target.value)} required type="url" value={linkUrl} /><label htmlFor="link-description">Opis (opcjonalnie)</label><textarea id="link-description" maxLength={4000} onChange={(event) => setLinkDescription(event.target.value)} rows={3} value={linkDescription} /><div className="form-actions"><button className="button button-quiet" onClick={() => setEditor(null)} type="button">Anuluj</button><button className="button button-primary" type="submit">Zapisz link</button></div></form></Modal>}
    </section>
  );
}
